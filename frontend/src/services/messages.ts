import { ApiError, API_BASE_URL, apiFetch } from './http'
import {
  clearAccessToken,
  getAccessToken,
  notifyUnauthorized,
} from './token'
import type {
  ChatMessage,
  MessageKind,
  MessagePage,
  MessageRole,
  MessageStatus,
  MessageStreamDone,
  MessageStreamMeta,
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

export interface MessageStreamHandlers {
  onMeta?: (meta: MessageStreamMeta) => void
  onDelta?: (text: string) => void
  onDone?: (payload: MessageStreamDone) => void
  onSnapshot?: (payload: unknown) => void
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

interface SSEEvent {
  event: string
  data: string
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

async function throwResponseError(response: Response): Promise<never> {
  let payload: unknown = null
  try {
    payload = await response.json()
  } catch {
    // 保留 HTTP 状态作为兜底错误。
  }

  if (response.status === 401) {
    clearAccessToken()
    notifyUnauthorized()
  }

  const record = payload as { message?: string; code?: number } | null
  throw new ApiError(
    record?.message || `消息发送失败（${response.status}）`,
    response.status,
    record?.code,
  )
}

export const messagesApi = {
  async list(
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
  },

  async stream(
    conversationId: string,
    payload: { clientMessageId: string; content: string },
    handlers: MessageStreamHandlers,
    signal?: AbortSignal,
  ): Promise<void> {
    const token = getAccessToken()
    const headers = new Headers({
      Accept: 'text/event-stream',
      'Content-Type': 'application/json',
    })
    if (token) headers.set('Authorization', `Bearer ${token}`)

    const response = await fetch(
      `${API_BASE_URL}/conversations/${conversationId}/messages`,
      {
        method: 'POST',
        headers,
        credentials: 'include',
        body: JSON.stringify(payload),
        signal,
      },
    )

    if (!response.ok) await throwResponseError(response)

    const contentType = response.headers.get('content-type') ?? ''

    // 兼容后端先返回普通 JSON、之后再升级 SSE 的过渡阶段。
    if (contentType.includes('application/json')) {
      const body = (await response.json()) as {
        code?: number
        data?: unknown
        message?: string
      }
      if (typeof body.code === 'number' && body.code !== 0) {
        throw new ApiError(body.message || '消息发送失败', response.status, body.code)
      }
      handlers.onSnapshot?.(body.data ?? body)
      return
    }

    if (!response.body) {
      throw new ApiError('浏览器无法读取消息流', response.status, 'NO_STREAM')
    }

    const reader = response.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''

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
      if (event.event === 'done') {
        handlers.onDone?.(data as MessageStreamDone)
        return
      }
      if (event.event === 'error') {
        const message =
          typeof data === 'string'
            ? data
            : ((data as { message?: string }).message ?? '模型生成失败')
        throw new ApiError(message, 500, 'STREAM_ERROR')
      }
      if (event.event === 'snapshot') handlers.onSnapshot?.(data)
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
    } finally {
      reader.releaseLock()
    }
  },
}

