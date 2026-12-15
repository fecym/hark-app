import { sseMessageTransport } from './sseMessageTransport'
import { syncMessageTransport } from './syncMessageTransport'
import type { MessageTransport } from '../types/chat'

export type ChatTransportMode = 'sse' | 'json'

/**
 * 读取传输方式：
 * - VITE_CHAT_TRANSPORT=sse（默认）：走 /messages/stream；
 * - VITE_CHAT_TRANSPORT=json：回退到同步 /messages。
 *
 * 同步版只是保留为备用链路，不会和 SSE 业务代码互相调用。
 */
export function resolveChatTransportMode(): ChatTransportMode {
  const configured = (import.meta.env.VITE_CHAT_TRANSPORT ?? 'sse').trim().toLowerCase()
  return configured === 'json' || configured === 'sync' ? 'json' : 'sse'
}

export function getMessageTransport(): MessageTransport {
  return resolveChatTransportMode() === 'json'
    ? syncMessageTransport
    : sseMessageTransport
}

export const messageTransport = getMessageTransport()
