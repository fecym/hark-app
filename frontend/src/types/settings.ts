export interface LlmProfile {
  id: string
  name: string
  provider: string
  baseUrl: string
  hasApiKey: boolean
  apiKeyLast4?: string | null
  model: string
  timeoutSeconds: number
  temperature: number
  maxOutputTokens: number
  isDefault: boolean
  isActive: boolean
  createdAt?: string
  updatedAt?: string
}

export interface LlmProfileInput {
  name: string
  provider: string
  baseUrl: string
  apiKey?: string
  model: string
  timeoutSeconds: number
  temperature: number
  maxOutputTokens: number
  isActive: boolean
}
