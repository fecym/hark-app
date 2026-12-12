const TOKEN_STORAGE_KEY = 'token'
let memoryToken: string | null = null

export const UNAUTHORIZED_EVENT = 'harkUnauthorized'

export function getAccessToken(): string | null {
  if (memoryToken) return memoryToken

  try {
    memoryToken = localStorage.getItem(TOKEN_STORAGE_KEY)
    return memoryToken
  } catch {
    return null
  }
}

export function setAccessToken(token: string): void {
  memoryToken = token
  try {
    localStorage.setItem(TOKEN_STORAGE_KEY, token)
  } catch {
    // 浏览器禁用 localStorage 时，本次请求仍然可以使用内存中的登录态。
  }
}

export function clearAccessToken(): void {
  memoryToken = null
  try {
    localStorage.removeItem(TOKEN_STORAGE_KEY)
  } catch {
    // 忽略存储异常。
  }
}

export function notifyUnauthorized(): void {
  window.dispatchEvent(new CustomEvent(UNAUTHORIZED_EVENT))
}
