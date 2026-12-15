import { streamMessage } from '../api/messages'
import { ApiError } from '../services/http'
import type {
  MessageStreamDone,
  MessageStreamMeta,
  MessageTransport,
} from '../types/chat'

/**
 * SSE 主链路。
 *
 * 职责是把 SSE 事件流适配成统一 MessageTransport：
 * - 把增量回调继续传给工作区；
 * - 收齐完整文本后，构造与同步接口相同的数据结构返回；
 * - 支持 AbortSignal，用于“停止生成”。
 *
 * 它不直接操作 Vue 状态，也不修改聊天列表。
 */
export const sseMessageTransport: MessageTransport = {
  kind: 'sse',
  supportsStop: true,

  async send(input, handlers = {}, signal) {
    let meta: MessageStreamMeta | undefined
    let done: MessageStreamDone | undefined
    const chunks: string[] = []

    await streamMessage(
      input.conversationId,
      {
        clientMessageId: input.clientMessageId,
        content: input.content,
      },
      {
        onMeta(value) {
          meta = value
          handlers.onMeta?.(value)
        },
        onDelta(text) {
          chunks.push(text)
          handlers.onDelta?.(text)
        },
        onUsage(usage) {
          handlers.onUsage?.(usage)
        },
        onDone(value) {
          done = value
          handlers.onDone?.(value)
        },
      },
      signal,
    )

    if (!meta) {
      throw new ApiError('消息流缺少 meta 事件', 200, 'INVALID_STREAM')
    }
    if (!done) {
      throw new ApiError('消息流提前结束', 200, 'STREAM_INCOMPLETE')
    }

    const createdAt = Date.now()
    return {
      userMessage: {
        id: meta.userMessageId,
        role: 'user',
        kind: 'chat',
        content: input.content,
        status: 'completed',
        createdAt,
        clientMessageId: input.clientMessageId,
      },
      assistantMessage: {
        id: done.messageId || meta.assistantMessageId,
        role: 'assistant',
        kind: 'chat',
        content: chunks.join(''),
        status: done.status,
        createdAt,
        clientMessageId: null,
      },
      generationId: meta.generationId,
    }
  },
}
