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
 * 所有 FastAPI 请求的统一入口。
 *
 * Request interceptor:
 * - 自动携带 Authorization: Bearer <token>
 * - 自动设置 JSON Content-Type
 *
 * Response interceptor:
 * - 校验 { code, data, message }
 * - code !== 0 时抛出 ApiError
 * - 401 时清理 token 并通知应用跳转登录
 */
export async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getAccessToken()
  const headers = new Headers(init.headers)

  if (token && !headers.has('Authorization')) {
    headers.set('Authorization', `Bearer ${token}`)
  }

  if (init.body && !(init.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    credentials: 'include',
    headers,
  })

  let payload: unknown = null
  if (response.status !== 204) {
    const text = await response.text()
    if (text) {
      try {
        payload = JSON.parse(text)
      } catch {
        payload = null
      }
    }
  }

  if (response.status === 401 && token) {
    clearAccessToken()
    notifyUnauthorized()
  }

  if (!response.ok) {
    const message =
      isApiEnvelope(payload) && payload.message
        ? payload.message
        : response.status === 401
          ? '登录已失效，请重新登录'
          : '请求失败，请稍后重试'
    throw new ApiError(
      message,
      response.status,
      isApiEnvelope(payload) ? payload.code : undefined,
      isApiEnvelope(payload) ? payload.data : undefined,
    )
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
