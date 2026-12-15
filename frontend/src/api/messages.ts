import { ErrorCode } from './errorCodes'
import {
  ApiError,
  API_BASE_URL,
  apiFetch,
  buildApiHeaders,
  createApiError,
  handleUnauthorized,
  readResponsePayload,
} from '../services/http'
import { getAccessToken } from '../services/token'
import type {
  ChatMessage,
  MessageKind,
  MessagePage,
  MessageRole,
  MessageSendResult,
  MessageStatus,
  MessageStreamDone,
  MessageStreamErrorData,
  MessageStreamHandlers,
  MessageStreamMeta,
  MessageStreamUsage,
} from '../types/chat'

interface MessageResponse {
  id: string
  role: MessageRole
  kind?: MessageKind
  content: string
  status?: MessageStatus
  createdAt: string | number
  clientMessageId?: string | null
  gameSessionId?: string | null
  gameRoundId?: string | null
  metadata?: Record<string, unknown> | null
}

interface MessagePageResponse {
  list: MessageResponse[]
  total?: number
  hasMore?: boolean
  nextCursor?: string | null
}

interface SendMessageResponse {
  userMessage: MessageResponse
  assistantMessage: MessageResponse
  generationId: string
}

interface SSEEvent {
  event: string
  data: string
}

function toTimestamp(value: string | number): number {
  if (typeof value === 'number') return value
  const parsed = Date.parse(value)
  return Number.isNaN(parsed) ? Date.now() : parsed
}

export function normalizeMessage(item: MessageResponse): ChatMessage {
  return {
    id: item.id,
    role: item.role,
    kind: item.kind ?? 'chat',
    content: item.content,
    status: item.status ?? 'completed',
    createdAt: toTimestamp(item.createdAt),
    clientMessageId: item.clientMessageId ?? null,
    gameSessionId: item.gameSessionId ?? null,
    gameRoundId: item.gameRoundId ?? null,
    metadata: item.metadata ?? null,
  }
}

function parseSSEBlock(block: string): SSEEvent | null {
  const lines = block.split('\n')
  let event = 'message'
  const data: string[] = []

  for (const line of lines) {
    if (!line || line.startsWith(':')) continue
    if (line.startsWith('event:')) event = line.slice(6).trim()
    if (line.startsWith('data:')) data.push(line.slice(5).trimStart())
  }

  if (!data.length) return null
  return { event, data: data.join('\n') }
}

function parseJson(data: string): unknown {
  try {
    return JSON.parse(data)
  } catch {
    return data
  }
}

function asErrorData(value: unknown): MessageStreamErrorData {
  if (!value || typeof value !== 'object') return {}
  return value as MessageStreamErrorData
}

export async function listMessages(
  conversationId: string,
  params: { cursor?: string | null; limit?: number } = {},
): Promise<MessagePage> {
  const search = new URLSearchParams()
  if (params.cursor) search.set('cursor', params.cursor)
  search.set('limit', String(params.limit ?? 50))

  const data = await apiFetch<MessagePageResponse | MessageResponse[]>(
    `/conversations/${conversationId}/messages?${search.toString()}`,
  )
  const rawList = Array.isArray(data) ? data : data.list
  return {
    list: rawList.map(normalizeMessage).sort((a, b) => a.createdAt - b.createdAt),
    total: Array.isArray(data) ? undefined : data.total,
    hasMore: Array.isArray(data) ? false : Boolean(data.hasMore),
    nextCursor: Array.isArray(data) ? null : (data.nextCursor ?? null),
  }
}

/**
 * 同步发送：等待后端完整调用模型后，一次性返回 user/assistant 两条消息。
 * 这是 SSE 异常时的备用链路，响应格式保持统一 { code, data, message }。
 */
export async function sendMessage(
  conversationId: string,
  payload: { clientMessageId: string; content: string },
  signal?: AbortSignal,
): Promise<MessageSendResult> {
  const data = await apiFetch<SendMessageResponse>(
    `/conversations/${conversationId}/messages`,
    {
      method: 'POST',
      body: JSON.stringify(payload),
      signal,
    },
  )
  return {
    userMessage: normalizeMessage(data.userMessage),
    assistantMessage: normalizeMessage(data.assistantMessage),
    generationId: data.generationId,
  }
}

/**
 * SSE 发送：调用 /messages/stream，并把每个事件转换为类型化回调。
 *
 * 这里仍然属于 API 层：
 * - 不修改聊天列表；
 * - 不决定乐观消息怎么合并；
 * - 只负责 HTTP/SSE 解析和错误转换。
 */
export async function streamMessage(
  conversationId: string,
  payload: { clientMessageId: string; content: string },
  handlers: MessageStreamHandlers,
  signal?: AbortSignal,
): Promise<void> {
  const token = getAccessToken()
  const body = JSON.stringify(payload)
  const headers = buildApiHeaders(
    {
      method: 'POST',
      body,
      signal,
    },
    { Accept: 'text/event-stream' },
  )

  const response = await fetch(
    `${API_BASE_URL}/conversations/${conversationId}/messages/stream`,
    {
      method: 'POST',
      headers,
      credentials: 'include',
      body,
      signal,
    },
  )

  // prepare() 阶段的 4xx/5xx 仍然是普通 JSON 响应，复用统一错误处理。
  if (!response.ok) {
    const errorPayload = await readResponsePayload(response)
    handleUnauthorized(response, token)
    throw createApiError(response, errorPayload)
  }

  if (!response.body) {
    throw new ApiError('浏览器无法读取消息流', response.status, 'NO_STREAM')
  }

  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  let finished = false

  const dispatch = (event: SSEEvent) => {
    const data = parseJson(event.data)

    if (event.event === 'meta') {
      handlers.onMeta?.(data as MessageStreamMeta)
      return
    }

    if (event.event === 'delta') {
      const text = (data as { text?: string }).text ?? ''
      if (text) handlers.onDelta?.(text)
      return
    }

    if (event.event === 'usage') {
      handlers.onUsage?.(data as MessageStreamUsage)
      return
    }

    if (event.event === 'done') {
      handlers.onDone?.(data as MessageStreamDone)
      return
    }

    if (event.event === 'error') {
      const errorData = asErrorData(data)
      throw new ApiError(
        errorData.message || '模型生成失败',
        // HTTP 响应头早已是 200，真正的业务错误在事件 payload 中。
        response.status,
        errorData.code ?? ErrorCode.EXTERNAL_SERVICE_ERROR,
        data,
      )
    }
  }

  try {
    while (true) {
      const result = await reader.read()
      if (result.done) break

      buffer += decoder.decode(result.value, { stream: true }).replace(/\r\n/g, '\n')

      let boundary = buffer.indexOf('\n\n')
      while (boundary >= 0) {
        const block = buffer.slice(0, boundary)
        buffer = buffer.slice(boundary + 2)
        const event = parseSSEBlock(block)
        if (event) dispatch(event)
        boundary = buffer.indexOf('\n\n')
      }
    }

    buffer += decoder.decode()
    const finalEvent = parseSSEBlock(buffer.trim())
    if (finalEvent) dispatch(finalEvent)
    finished = true
  } finally {
    if (!finished) {
      try {
        await reader.cancel()
      } catch {
        // 请求已被 AbortController 取消时，cancel 也可能抛 AbortError，忽略即可。
      }
    }
    reader.releaseLock()
  }
}
