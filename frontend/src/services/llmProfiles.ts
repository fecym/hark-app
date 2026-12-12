import type {
  LlmProfile,
  LlmProfileInput,
  LlmProfileTestResult,
} from '../types/settings'
import { apiFetch } from './http'

export const llmProfilesApi = {
  list(): Promise<LlmProfile[]> {
    return apiFetch<LlmProfile[]>('/llm-profiles')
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

  test(id: string): Promise<LlmProfileTestResult> {
    return apiFetch<LlmProfileTestResult>(`/llm-profiles/${id}/test`, {
      method: 'POST',
    })
  },
}
