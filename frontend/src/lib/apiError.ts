import { ApiError } from '../services/http'

export function getApiErrorMessage(error: unknown, fallback: string): string {
  if (error instanceof ApiError) {
    if (error.status === 401) return '邮箱或密码不正确'
    if (error.status === 409) return '这个邮箱已经注册过了'
    return error.message
  }
  return fallback
}
