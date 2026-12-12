import type { ToneTemplate } from '../types/chat'
import { apiFetch } from './http'

export interface ToneWriteInput {
  name: string
  description: string
}

export const tonesApi = {
  list(): Promise<ToneTemplate[]> {
    return apiFetch<ToneTemplate[]>('/tones')
  },

  create(payload: ToneWriteInput): Promise<ToneTemplate> {
    return apiFetch<ToneTemplate>('/tones', {
      method: 'POST',
      body: JSON.stringify(payload),
    })
  },

  update(id: string, payload: ToneWriteInput): Promise<ToneTemplate> {
    return apiFetch<ToneTemplate>(`/tones/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    })
  },

  remove(id: string): Promise<null> {
    return apiFetch<null>(`/tones/${id}`, {
      method: 'DELETE',
    })
  },
}
