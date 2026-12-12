export interface AuthUser {
  id: string
  email: string
  phone?: string | null
  displayName: string
  isActive: boolean
  createdAt: string
  avatarUrl?: string | null
}

export interface AuthSession {
  accessToken: string
  tokenType: 'Bearer' | 'bearer' | string
  expiresAt: string
  user: AuthUser
}

export interface LoginInput {
  /** 可以是邮箱或手机号 */
  username: string
  password: string
}

export interface RegisterInput {
  email: string
  displayName: string
  password: string
}

export interface ProfileUpdateInput {
  displayName?: string
  phone?: string | null
}

export interface ChangePasswordInput {
  oldPassword: string
  newPassword: string
}
