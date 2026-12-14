import type { LlmProfile, LlmProfileInput } from '../types/settings'
import { apiFetch } from '../services/http'

export function getDefaultLlmProfile(): Promise<LlmProfile | null> {
  return apiFetch<LlmProfile | null>('/llm-profiles/get-default')
}

export function createLlmProfile(payload: LlmProfileInput): Promise<LlmProfile> {
  return apiFetch<LlmProfile>('/llm-profiles', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function updateLlmProfile(
  id: string,
  payload: Partial<LlmProfileInput>,
): Promise<LlmProfile> {
  return apiFetch<LlmProfile>(`/llm-profiles/${id}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  })
}

export function deleteLlmProfile(id: string): Promise<null> {
  return apiFetch<null>(`/llm-profiles/${id}`, {
    method: 'DELETE',
  })
}

export function setDefaultLlmProfile(id: string): Promise<LlmProfile> {
  return apiFetch<LlmProfile>(`/llm-profiles/${id}/set-default`, {
    method: 'POST',
  })
}
