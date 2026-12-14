import type {
  AuthSession,
  AuthUser,
  ChangePasswordInput,
  LoginInput,
  RegisterInput,
} from '../types/auth'
import { apiFetch } from '../services/http'

export function login(payload: LoginInput): Promise<AuthSession> {
  return apiFetch<AuthSession>('/auth/login', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function register(payload: RegisterInput): Promise<AuthSession> {
  return apiFetch<AuthSession>('/auth/register', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function getMe(): Promise<AuthUser> {
  return apiFetch<AuthUser>('/auth/me')
}

export function logout(): Promise<null> {
  return apiFetch<null>('/auth/logout', {
    method: 'POST',
  })
}

export function changePassword(payload: ChangePasswordInput): Promise<null> {
  return apiFetch<null>('/auth/change-password', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}
