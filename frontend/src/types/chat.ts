export type AssistantKey = 'listen' | 'pick' | 'night' | 'translate' | 'spark'

export type GameType = 'riddle' | 'idiom' | 'poemNext' | 'poemChain' | 'brain'

export type MessageRole = 'user' | 'assistant'

export type MessageStatus = 'complete' | 'streaming' | 'cancelled'

export interface ChatMessage {
  id: string
  role: MessageRole
  content: string
  createdAt: number
  status: MessageStatus
}

export interface Persona {
  aiName: string
  userName: string
  toneKey: string
  toneText: string
  maxReplyLen: number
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

export interface Conversation {
  id: string
  title: string
  assistantKey: AssistantKey
  persona: Persona
  messages: ChatMessage[]
  game: GameSession | null
  createdAt: number
  updatedAt: number
}

export interface GameSession {
  id: string
  type: GameType
  name: string
  status: 'asking'
  questionIndex: number
  streak: number
  correctCount: number
  startedAt: number
}

export interface StreamingState {
  conversationId: string
  messageId: string
}
