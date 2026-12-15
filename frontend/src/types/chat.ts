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

export interface MessageSendResult {
  userMessage: ChatMessage
  assistantMessage: ChatMessage
  generationId: string
}

export interface MessageStreamMeta {
  userMessageId: string
  assistantMessageId: string
  generationId: string
}

export interface MessageStreamUsage {
  inputTokens: number
  outputTokens: number
}

export interface MessageStreamDone {
  messageId: string
  status: MessageStatus
  userMessageId?: string
  generationId?: string
}

export interface MessageStreamErrorData {
  code?: number
  message?: string
  persisted?: boolean
  userMessageId?: string
  assistantMessageId?: string
  generationId?: string
  providerStatus?: number
  providerMessage?: string
}

/**
 * 消息发送过程中可选的增量回调。
 *
 * 同步 transport 不调用这些回调，SSE transport 会调用；
 * useChatWorkspace 只关心“是否收到增量”，不关心底层是不是 SSE。
 */
export interface MessageStreamHandlers {
  onMeta?: (meta: MessageStreamMeta) => void
  onDelta?: (text: string) => void
  onUsage?: (usage: MessageStreamUsage) => void
  onDone?: (payload: MessageStreamDone) => void
}

export interface MessageTransportInput {
  conversationId: string
  clientMessageId: string
  content: string
}

/**
 * 同步 JSON 和 SSE 都实现这一个接口。
 *
 * 这样工作区不需要写 if (isSSE) 分支；
 * 切换传输只需要改 VITE_CHAT_TRANSPORT。
 */
export interface MessageTransport {
  readonly kind: 'sync' | 'sse'
  readonly supportsStop: boolean
  send(
    input: MessageTransportInput,
    handlers?: MessageStreamHandlers,
    signal?: AbortSignal,
  ): Promise<MessageSendResult>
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
