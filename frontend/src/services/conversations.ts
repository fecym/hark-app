import type {
  AIConfig,
  AssistantKey,
  ConversationDetail,
  ConversationSummary,
} from '../types/chat'
import { apiFetch } from './http'
import { normalizeMessage } from './messages'

interface ConversationSummaryResponse {
  id: string
  title: string
  assistantKey: AssistantKey
  status?: ConversationSummary['status']
  titleSource?: ConversationSummary['titleSource']
  titleGeneratedAt?: string | number | null
  lastMessageAt?: string | number | null
  messagePreview?: string | null
  createdAt: string | number
  updatedAt: string | number
}

interface AIConfigResponse {
  id: string
  conversationId: string
  aiName: string
  userName: string
  toneTemplateId?: string | null
  toneKey?: string | null
  toneText: string
  maxReplyLen: number
  version: number
  updatedAt: string | number
}

interface ConversationDetailResponse extends ConversationSummaryResponse {
  aiConfig: AIConfigResponse
  messages?: unknown[]
}

interface ConversationListResponse {
  list: ConversationSummaryResponse[]
  total?: number
  hasMore?: boolean
}

export interface ConversationUpdateResult {
  id: string
  title: string
  status?: ConversationSummary['status']
  titleSource?: ConversationSummary['titleSource']
  updatedAt: number
}

export interface AIConfigPatch {
  version: number
  aiName: string
  userName: string
  toneTemplateId: string | null
  toneKey: string | null
  toneText: string
  maxReplyLen: number
}

function toTimestamp(value: string | number | null | undefined): number {
  if (typeof value === 'number') return value
  if (!value) return Date.now()
  const parsed = Date.parse(value)
  return Number.isNaN(parsed) ? Date.now() : parsed
}

function normalizeSummary(item: ConversationSummaryResponse): ConversationSummary {
  return {
    id: item.id,
    title: item.title,
    assistantKey: item.assistantKey,
    status: item.status ?? 'active',
    titleSource: item.titleSource ?? 'default',
    titleGeneratedAt:
      item.titleGeneratedAt === null || item.titleGeneratedAt === undefined
        ? null
        : toTimestamp(item.titleGeneratedAt),
    lastMessageAt:
      item.lastMessageAt === null || item.lastMessageAt === undefined
        ? null
        : toTimestamp(item.lastMessageAt),
    messagePreview: item.messagePreview ?? null,
    createdAt: toTimestamp(item.createdAt),
    updatedAt: toTimestamp(item.updatedAt),
  }
}

function normalizeAIConfig(item: AIConfigResponse): AIConfig {
  return {
    id: item.id,
    conversationId: item.conversationId,
    aiName: item.aiName,
    userName: item.userName,
    toneTemplateId: item.toneTemplateId ?? null,
    toneKey: item.toneKey ?? null,
    toneText: item.toneText,
    maxReplyLen: item.maxReplyLen,
    version: item.version,
    updatedAt: toTimestamp(item.updatedAt),
  }
}

function normalizeDetail(item: ConversationDetailResponse): ConversationDetail {
  return {
    ...normalizeSummary(item),
    aiConfig: normalizeAIConfig(item.aiConfig),
    messages: Array.isArray(item.messages)
      ? item.messages.map((message) =>
          normalizeMessage(message as Parameters<typeof normalizeMessage>[0]),
        )
      : [],
    game: null,
  }
}

export const conversationsApi = {
  async list(): Promise<ConversationSummary[]> {
    const data = await apiFetch<ConversationListResponse | ConversationSummaryResponse[]>(
      '/conversations?page=1&pageSize=50',
    )
    const items = Array.isArray(data) ? data : data.list
    return items.map(normalizeSummary).sort((a, b) => b.updatedAt - a.updatedAt)
  },

  async get(id: string): Promise<ConversationDetail> {
    const data = await apiFetch<ConversationDetailResponse>(`/conversations/${id}`)
    return normalizeDetail(data)
  },

  async create(assistantKey: AssistantKey, title?: string): Promise<ConversationDetail> {
    const data = await apiFetch<ConversationDetailResponse>('/conversations', {
      method: 'POST',
      body: JSON.stringify({ assistantKey, title: title || null }),
    })
    return normalizeDetail(data)
  },

  async update(
    id: string,
    payload: { title?: string; status?: ConversationSummary['status'] },
  ): Promise<ConversationUpdateResult> {
    const data = await apiFetch<Partial<ConversationSummaryResponse> & { id: string; title: string }>(
      `/conversations/${id}`,
      {
        method: 'PATCH',
        body: JSON.stringify(payload),
      },
    )
    return {
      id: data.id,
      title: data.title,
      status: data.status,
      titleSource: data.titleSource,
      updatedAt: data.updatedAt ? toTimestamp(data.updatedAt) : Date.now(),
    }
  },

  remove(id: string): Promise<null> {
    return apiFetch<null>(`/conversations/${id}`, { method: 'DELETE' })
  },

  async updateAIConfig(id: string, payload: AIConfigPatch): Promise<AIConfig> {
    const data = await apiFetch<AIConfigResponse>(`/conversations/${id}/ai-config`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    })
    return normalizeAIConfig(data)
  },

  async resetAIConfig(id: string): Promise<AIConfig> {
    const data = await apiFetch<AIConfigResponse>(
      `/conversations/${id}/ai-config/reset`,
      { method: 'POST' },
    )
    return normalizeAIConfig(data)
  },
}

