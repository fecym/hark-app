import type { AuthUser, ProfileUpdateInput } from '../types/auth'
import { apiFetch } from '../services/http'

export function updateProfile(
  payload: ProfileUpdateInput,
  userId: string,
): Promise<AuthUser> {
  return apiFetch<AuthUser>(`/users/${userId}`, {
    method: 'PUT',
    body: JSON.stringify(payload),
  })
}
