export type LlmApiProtocol = 'chat_completions' | 'responses'

export interface LlmProfile {
  id: string
  name: string
  provider: string
  apiProtocol: LlmApiProtocol
  baseUrl: string
  hasApiKey: boolean
  apiKeyLast4?: string | null
  model: string
  timeoutSeconds: number
  temperature: number | null
  maxOutputTokens: number
  isDefault: boolean
  isActive: boolean
  createdAt?: string
  updatedAt?: string
}

export interface LlmProfileInput {
  name: string
  provider: string
  apiProtocol: LlmApiProtocol
  baseUrl: string
  apiKey?: string
  model: string
  timeoutSeconds: number
  temperature: number | null
  maxOutputTokens: number
  isActive: boolean
}
