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
  key: AssistantKey
  name: string
  shortName: string
  description: string
  greeting: string
  systemHint: string
  defaultToneKey: string
  defaultMaxReplyLen: number
}

export interface ToneTemplate {
  key: string
  name: string
  description: string
  builtin?: boolean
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
