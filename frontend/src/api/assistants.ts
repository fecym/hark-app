import type { Assistant } from '../types/chat'
import { apiFetch } from '../services/http'

interface AssistantPresetResponse {
  id: string
  key: Assistant['key']
  name: string
  description: string
  greeting: string
  defaultAiName: string
  defaultUserName: string
  defaultToneKey: string
  defaultToneText: string
  defaultMaxReplyLen: number
  version: number
  isActive: boolean
  sortOrder: number
}

function toAssistant(preset: AssistantPresetResponse): Assistant {
  return {
    id: preset.id,
    key: preset.key,
    name: preset.name,
    shortName: Array.from(preset.name)[0] ?? preset.name,
    description: preset.description,
    greeting: preset.greeting,
    defaultAiName: preset.defaultAiName,
    defaultUserName: preset.defaultUserName,
    defaultToneKey: preset.defaultToneKey,
    defaultToneText: preset.defaultToneText,
    defaultMaxReplyLen: preset.defaultMaxReplyLen,
    version: preset.version,
  }
}

export async function listAssistants(): Promise<Assistant[]> {
  const presets = await apiFetch<AssistantPresetResponse[]>('/assistants')
  return presets.map(toAssistant)
}

export async function getAssistant(key: string): Promise<Assistant> {
  const preset = await apiFetch<AssistantPresetResponse>(`/assistants/${key}`)
  return toAssistant(preset)
}
