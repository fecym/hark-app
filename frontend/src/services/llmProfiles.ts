import type { LlmProfile, LlmProfileInput } from '../types/settings'
import { apiFetch } from './http'

export const llmProfilesApi = {
  getDefault(): Promise<LlmProfile | null> {
    return apiFetch<LlmProfile | null>('/llm-profiles/get-default')
  },

  create(payload: LlmProfileInput): Promise<LlmProfile> {
    return apiFetch<LlmProfile>('/llm-profiles', {
      method: 'POST',
      body: JSON.stringify(payload),
    })
  },

  update(id: string, payload: Partial<LlmProfileInput>): Promise<LlmProfile> {
    return apiFetch<LlmProfile>(`/llm-profiles/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    })
  },

  remove(id: string): Promise<null> {
    return apiFetch<null>(`/llm-profiles/${id}`, {
      method: 'DELETE',
    })
  },

  setDefault(id: string): Promise<LlmProfile> {
    return apiFetch<LlmProfile>(`/llm-profiles/${id}/set-default`, {
      method: 'POST',
    })
  },
}
