export type AssistantKey = 'listen' | 'pick' | 'night' | 'translate' | 'spark'

export type GameType = 'riddle' | 'idiom' | 'poemNext' | 'poemChain' | 'brain'

export type MessageRole = 'user' | 'assistant' | 'system'

export type MessageKind =
  | 'chat'
  | 'greeting'
  | 'gameQuestion'
  | 'gameAnswer'
  | 'gameHint'
  | 'gameResult'
  | 'gameSummary'

export type MessageStatus =
  | 'pending'
  | 'streaming'
  | 'completed'
  | 'failed'
  | 'cancelled'

export interface ChatMessage {
  id: string
  role: MessageRole
  kind: MessageKind
  content: string
  status: MessageStatus
  createdAt: number
  clientMessageId?: string | null
  gameSessionId?: string | null
  gameRoundId?: string | null
  metadata?: Record<string, unknown> | null
}

export interface AIConfig {
  id: string
  conversationId: string
  aiName: string
  userName: string
  toneTemplateId: string | null
  toneKey: string | null
  toneText: string
  maxReplyLen: number
  version: number
  updatedAt: number
}

export interface ConversationSummary {
  id: string
  title: string
  assistantKey: AssistantKey
  status: 'active' | 'archived' | 'deleted'
  titleSource?: 'default' | 'auto' | 'user'
  titleGeneratedAt?: number | null
  lastMessageAt: number | null
  messagePreview: string | null
  createdAt: number
  updatedAt: number
}

export interface ConversationDetail extends ConversationSummary {
  aiConfig: AIConfig
  messages: ChatMessage[]
  game: GameSession | null
}

export type Conversation = ConversationDetail

export interface GameRound {
  id: string
  roundNo: number
  promptText: string
  status: 'asking' | 'answered' | 'skipped'
  hintText?: string | null
}

export interface GameSession {
  id: string
  gameType: GameType
  status: 'active' | 'completed' | 'abandoned'
  score: number
  correctCount: number
  totalRounds: number
  streak: number
  maxStreak: number
  currentRoundNo: number
  startedAt: number
  endedAt: number | null
  currentRound: GameRound | null
}

export interface GameStartResult {
  gameSession: GameSession
  currentRound: GameRound
  messages: ChatMessage[]
}

export interface GameAnswerResult {
  isCorrect: boolean
  correctAnswer: string | null
  gameSession: GameSession
  nextRound: GameRound | null
  messages: ChatMessage[]
}

export interface GameHintResult {
  hintText: string
  gameSession: GameSession
  messages: ChatMessage[]
}

export interface GameEndResult {
  gameSession: GameSession
  messages: ChatMessage[]
}

export interface MessagePage {
  list: ChatMessage[]
  total?: number
  hasMore: boolean
  nextCursor: string | null
}

export interface MessageStreamMeta {
  userMessageId: string
  assistantMessageId: string
  generationId?: string
}

export interface MessageStreamDone {
  messageId: string
  status: MessageStatus
}

export interface StreamingState {
  conversationId: string
  userMessageId: string
  assistantMessageId: string | null
}

export interface Assistant {
  id?: string
  key: AssistantKey
  name: string
  shortName: string
  description: string
  greeting: string
  systemHint?: string
  defaultAiName?: string
  defaultUserName?: string
  defaultToneKey: string
  defaultToneText?: string
  defaultMaxReplyLen: number
  version?: number
}

export interface ToneTemplate {
  id: string
  key: string
  name: string
  description: string
  isBuiltin: boolean
  isActive?: boolean
  sortOrder?: number
}
