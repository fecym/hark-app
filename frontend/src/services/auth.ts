import type {
  AuthSession,
  AuthUser,
  ChangePasswordInput,
  LoginInput,
  ProfileUpdateInput,
  RegisterInput,
} from '../types/auth'
import { apiFetch } from './http'

export const authApi = {
  login(payload: LoginInput): Promise<AuthSession> {
    return apiFetch<AuthSession>('/auth/login', {
      method: 'POST',
      body: JSON.stringify(payload),
    })
  },

  register(payload: RegisterInput): Promise<AuthSession> {
    return apiFetch<AuthSession>('/auth/register', {
      method: 'POST',
      body: JSON.stringify(payload),
    })
  },

  me(): Promise<AuthUser> {
    return apiFetch<AuthUser>('/auth/me')
  },

  logout(): Promise<null> {
    return apiFetch<null>('/auth/logout', {
      method: 'POST',
    })
  },

  updateProfile(payload: ProfileUpdateInput, id: string): Promise<AuthUser> {
    return apiFetch<AuthUser>('/users/' + id, {
      method: 'PUT',
      body: JSON.stringify(payload),
    })
  },

  changePassword(payload: ChangePasswordInput): Promise<null> {
    return apiFetch<null>('/auth/change-password', {
      method: 'PUT',
      body: JSON.stringify(payload),
    })
  },
}
