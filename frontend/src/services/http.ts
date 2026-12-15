import { ErrorCode } from '../api/errorCodes'
import {
  clearAccessToken,
  getAccessToken,
  notifyUnauthorized,
} from './token'

export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? '/api'

export interface ApiEnvelope<T> {
  code: number
  data: T
  message: string
}

export class ApiError extends Error {
  status: number
  code?: number | string
  data?: unknown

  constructor(
    message: string,
    status: number,
    code?: number | string,
    data?: unknown,
  ) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.data = data
  }
}

function isApiEnvelope(value: unknown): value is ApiEnvelope<unknown> {
  return (
    typeof value === 'object' &&
    value !== null &&
    'code' in value &&
    'data' in value &&
    'message' in value
  )
}

/**
 * 构建普通 JSON 与 SSE 请求共用的请求头。
 *
 * 这样 token 注入和 Content-Type 规则只维护一份；
 * SSE 请求只需要额外传入 Accept: text/event-stream。
 */
export function buildApiHeaders(
  init: RequestInit = {},
  extraHeaders?: HeadersInit,
): Headers {
  const token = getAccessToken()
  const headers = new Headers(init.headers)

  if (token && !headers.has('Authorization')) {
    headers.set('Authorization', `Bearer ${token}`)
  }

  if (init.body && !(init.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }

  if (extraHeaders) {
    new Headers(extraHeaders).forEach((value, key) => {
      headers.set(key, value)
    })
  }

  return headers
}

/** 读取响应体；非 JSON 内容不直接抛错，由后续统一错误处理兜底。 */
export async function readResponsePayload(response: Response): Promise<unknown> {
  if (response.status === 204) return null
  const text = await response.text()
  if (!text) return null
  try {
    return JSON.parse(text)
  } catch {
    return null
  }
}

/** 401 时清理本地 token，并通知应用跳转登录。 */
export function handleUnauthorized(
  response: Response,
  requestToken: string | null,
): void {
  if (response.status === 401 && requestToken) {
    clearAccessToken()
    notifyUnauthorized()
  }
}

/** 把非 2xx 响应转换成统一的 ApiError。 */
export function createApiError(response: Response, payload: unknown): ApiError {
  const envelope = isApiEnvelope(payload) ? payload : null
  const message =
    envelope?.message ||
    (response.status === 401
      ? '登录已失效，请重新登录'
      : '请求失败，请稍后重试')

  return new ApiError(
    message,
    response.status,
    envelope?.code,
    envelope?.data,
  )
}

/**
 * 普通 JSON 请求的统一入口。
 *
 * Request interceptor:
 * - 自动携带 Authorization: Bearer <token>
 * - 自动设置 JSON Content-Type
 *
 * Response interceptor:
 * - 校验 { code, data, message }
 * - 非 2xx 或 code !== 0 时抛出 ApiError
 * - 401 时清理 token 并通知应用跳转登录
 *
 * SSE 请求不能等响应体全部结束，因此走 messages.ts 中的流式 fetch；
 * 但它复用上面的 buildApiHeaders / readResponsePayload / createApiError。
 */
export async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getAccessToken()
  const headers = buildApiHeaders(init)

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    credentials: 'include',
    headers,
  })

  const payload = await readResponsePayload(response)

  handleUnauthorized(response, token)

  if (!response.ok) {
    throw createApiError(response, payload)
  }

  if (response.status === 204) {
    return undefined as T
  }

  if (!isApiEnvelope(payload)) {
    throw new ApiError('后端响应格式不正确', response.status, 'INVALID_RESPONSE')
  }

  if (payload.code !== ErrorCode.SUCCESS) {
    throw new ApiError(
      payload.message || '请求失败，请稍后重试',
      response.status,
      payload.code,
      payload.data,
    )
  }

  return payload.data as T
}
