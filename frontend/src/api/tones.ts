import type { ToneTemplate } from '../types/chat'
import { apiFetch } from '../services/http'

export interface ToneWriteInput {
  name: string
  description: string
}

export function listTones(): Promise<ToneTemplate[]> {
  return apiFetch<ToneTemplate[]>('/tones')
}

export function createTone(payload: ToneWriteInput): Promise<ToneTemplate> {
  return apiFetch<ToneTemplate>('/tones', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function updateTone(id: string, payload: ToneWriteInput): Promise<ToneTemplate> {
  return apiFetch<ToneTemplate>(`/tones/${id}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  })
}

export function deleteTone(id: string): Promise<null> {
  return apiFetch<null>(`/tones/${id}`, {
    method: 'DELETE',
  })
}
