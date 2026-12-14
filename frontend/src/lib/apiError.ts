import { ErrorCode } from '../api/errorCodes'
import { ApiError } from '../services/http'

export function getApiErrorMessage(error: unknown, fallback: string): string {
  if (error instanceof ApiError) {
    if (error.code === ErrorCode.UNAUTHORIZED) return '邮箱或密码不正确'
    if (error.code === ErrorCode.CONFLICT) return '这个邮箱已经注册过了'
    return error.message
  }
  return fallback
}
