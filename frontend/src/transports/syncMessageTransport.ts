import { sendMessage } from '../api/messages'
import type { MessageTransport } from '../types/chat'

/**
 * 同步备份链路。
 *
 * 调用 POST /messages，等模型完整回复后返回最终结果。
 * 它不消费增量回调，也不刻意伪装成流式；只实现统一 MessageTransport 接口，
 * 方便工作区用环境变量在整个链路之间切换。
 */
export const syncMessageTransport: MessageTransport = {
  kind: 'sync',
  supportsStop: false,

  send(input, _handlers, signal) {
    return sendMessage(
      input.conversationId,
      {
        clientMessageId: input.clientMessageId,
        content: input.content,
      },
      signal,
    )
  },
}
