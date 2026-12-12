import { defineStore } from 'pinia'
import { getAssistant } from '../data/assistants'
import { BUILTIN_TONES, findTone } from '../data/tones'
import {
  GAME_DEFINITIONS,
  getGameQuestion,
  judgeGameAnswer,
} from '../data/games'
import { makeTitle } from '../lib/format'
import { generateMockReply } from '../lib/mockReplies'
import type {
  AssistantKey,
  ChatMessage,
  Conversation,
  GameSession,
  GameType,
  Persona,
  StreamingState,
  ToneTemplate,
} from '../types/chat'

const STORAGE_KEY = 'harkChatStore'
const STORAGE_VERSION = 1
let streamTimer: number | null = null

export interface ChatState {
  conversations: Conversation[]
  currentId: string | null
  customTones: ToneTemplate[]
  streaming: StreamingState | null
  sidebarOpen: boolean
  configOpen: boolean
}

interface PersistedChatState {
  version: number
  conversations: Conversation[]
  currentId: string | null
  customTones: ToneTemplate[]
}

function createId(prefix: string): string {
  if (typeof crypto !== 'undefined' && 'randomUUID' in crypto) {
    return `${prefix}_${crypto.randomUUID()}`
  }
  return `${prefix}_${Date.now()}_${Math.random().toString(16).slice(2)}`
}

function buildPersona(assistantKey: AssistantKey): Persona {
  const assistant = getAssistant(assistantKey)
  const tone = findTone(assistant.defaultToneKey, BUILTIN_TONES) ?? BUILTIN_TONES[0]
  return {
    aiName: '小记',
    userName: '你',
    toneKey: tone.key,
    toneText: tone.description,
    maxReplyLen: assistant.defaultMaxReplyLen,
  }
}

function createMessage(
  role: ChatMessage['role'],
  content: string,
  status: ChatMessage['status'] = 'complete',
): ChatMessage {
  return {
    id: createId('msg'),
    role,
    content,
    status,
    createdAt: Date.now(),
  }
}

function seedConversations(): Conversation[] {
  const listen = getAssistant('listen')
  const pick = getAssistant('pick')
  const now = Date.now()

  return [
    {
      id: createId('conv'),
      title: '被领导当众骂了',
      assistantKey: 'listen',
      persona: buildPersona('listen'),
      messages: [
        createMessage('assistant', listen.greeting),
        createMessage('user', '今天被领导当众骂了'),
        createMessage('assistant', '听起来挺委屈的，是当着很多人的面说的吗？'),
      ],
      game: null,
      createdAt: now - 1000 * 60 * 25,
      updatedAt: now - 1000 * 60 * 20,
    },
    {
      id: createId('conv'),
      title: pick.name,
      assistantKey: 'pick',
      persona: buildPersona('pick'),
      messages: [createMessage('assistant', pick.greeting)],
      game: null,
      createdAt: now - 1000 * 60 * 10,
      updatedAt: now - 1000 * 60 * 10,
    },
  ]
}

function createInitialState(): ChatState {
  const conversations = seedConversations()
  return {
    conversations,
    currentId: conversations[0]?.id ?? null,
    customTones: [],
    streaming: null,
    sidebarOpen: false,
    configOpen: false,
  }
}

function loadPersistedState(): Pick<
  ChatState,
  'conversations' | 'currentId' | 'customTones'
> | null {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    if (!raw) return null
    const saved = JSON.parse(raw) as PersistedChatState
    if (saved.version !== STORAGE_VERSION || !Array.isArray(saved.conversations)) {
      return null
    }
    return {
      conversations: saved.conversations,
      currentId: saved.currentId,
      customTones: Array.isArray(saved.customTones) ? saved.customTones : [],
    }
  } catch {
    return null
  }
}

export function persistChatState(state: ChatState): void {
  try {
    const payload: PersistedChatState = {
      version: STORAGE_VERSION,
      conversations: state.conversations,
      currentId: state.currentId,
      customTones: state.customTones,
    }
    localStorage.setItem(STORAGE_KEY, JSON.stringify(payload))
  } catch {
    // localStorage 可能被禁用或空间不足，演示场景下静默降级。
  }
}

function updateConversation(
  conversations: Conversation[],
  id: string,
  updater: (conversation: Conversation) => Conversation,
): Conversation[] {
  return conversations.map((conversation) =>
    conversation.id === id ? updater(conversation) : conversation,
  )
}

function replaceMessage(
  conversation: Conversation,
  messageId: string,
  updater: (message: ChatMessage) => ChatMessage,
): Conversation {
  return {
    ...conversation,
    messages: conversation.messages.map((message) =>
      message.id === messageId ? updater(message) : message,
    ),
    updatedAt: Date.now(),
  }
}

function appendMessage(
  conversation: Conversation,
  message: ChatMessage,
): Conversation {
  return {
    ...conversation,
    messages: [...conversation.messages, message],
    updatedAt: Date.now(),
  }
}

export const useChatStore = defineStore('chat', {
  state: (): ChatState => {
    const saved = loadPersistedState()
    const fallback = createInitialState()
    return {
      ...fallback,
      ...saved,
      streaming: null,
      sidebarOpen: false,
      configOpen: false,
    }
  },

  getters: {
    currentConversation(state): Conversation | null {
      return (
        state.conversations.find(
          (conversation) => conversation.id === state.currentId,
        ) ?? null
      )
    },
  },

  actions: {
    selectConversation(id: string) {
      const exists = this.conversations.some((conversation) => conversation.id === id)
      if (!exists) return
      this.currentId = id
      this.sidebarOpen = false
      this.configOpen = false
    },

    createConversation(assistantKey: AssistantKey): string {
      const assistant = getAssistant(assistantKey)
      const id = createId('conv')
      const now = Date.now()
      const conversation: Conversation = {
        id,
        title: assistant.name,
        assistantKey,
        persona: buildPersona(assistantKey),
        messages: [createMessage('assistant', assistant.greeting)],
        game: null,
        createdAt: now,
        updatedAt: now,
      }

      this.conversations = [conversation, ...this.conversations]
      this.currentId = id
      this.sidebarOpen = false
      this.configOpen = false
      return id
    },

    updatePersona(patch: Partial<Persona>) {
      const conversation = this.currentConversation
      if (!conversation) return
      this.conversations = updateConversation(
        this.conversations,
        conversation.id,
        (item) => ({
          ...item,
          persona: { ...item.persona, ...patch },
        }),
      )
    },

    applyTone(key: string) {
      const conversation = this.currentConversation
      if (!conversation) return
      const tone = findTone(key, this.customTones)
      if (!tone) return
      this.updatePersona({
        toneKey: tone.key,
        toneText: tone.description,
      })
    },

    saveCustomTone(tone: ToneTemplate) {
      const exists = this.customTones.some((item) => item.key === tone.key)
      this.customTones = exists
        ? this.customTones.map((item) => (item.key === tone.key ? tone : item))
        : [...this.customTones, tone]

      const conversation = this.currentConversation
      if (conversation?.persona.toneKey === tone.key) {
        this.updatePersona({ toneText: tone.description })
      }
    },

    deleteCustomTone(key: string) {
      this.customTones = this.customTones.filter((tone) => tone.key !== key)
      const conversation = this.currentConversation
      if (conversation?.persona.toneKey === key) {
        this.updatePersona({ toneKey: '' })
      }
    },

    streamAssistantMessage(conversationId: string, fullText: string) {
      if (streamTimer !== null) {
        window.clearInterval(streamTimer)
        streamTimer = null
      }

      const assistantMessage = createMessage('assistant', '', 'streaming')
      const characters = Array.from(fullText)
      let cursor = 0

      this.conversations = updateConversation(
        this.conversations,
        conversationId,
        (conversation) => appendMessage(conversation, assistantMessage),
      )
      this.streaming = { conversationId, messageId: assistantMessage.id }

      streamTimer = window.setInterval(() => {
        cursor = Math.min(characters.length, cursor + 2)
        this.conversations = updateConversation(
          this.conversations,
          conversationId,
          (conversation) =>
            replaceMessage(conversation, assistantMessage.id, (message) => ({
              ...message,
              content: characters.slice(0, cursor).join(''),
            })),
        )

        if (cursor >= characters.length) {
          if (streamTimer !== null) {
            window.clearInterval(streamTimer)
            streamTimer = null
          }
          this.conversations = updateConversation(
            this.conversations,
            conversationId,
            (conversation) =>
              replaceMessage(conversation, assistantMessage.id, (message) => ({
                ...message,
                status: 'complete',
              })),
          )
          this.streaming = null
        }
      }, 32)
    },

    beginGame(type: GameType) {
      const conversation = this.currentConversation
      if (!conversation || conversation.game) return

      const game = GAME_DEFINITIONS[type]
      const gameSession: GameSession = {
        id: createId('game'),
        type,
        name: game.name,
        status: 'asking',
        questionIndex: 0,
        streak: 0,
        correctCount: 0,
        startedAt: Date.now(),
      }

      this.conversations = updateConversation(
        this.conversations,
        conversation.id,
        (item) => ({
          ...item,
          game: gameSession,
          updatedAt: Date.now(),
        }),
      )

      this.streamAssistantMessage(conversation.id, game.questions[0].prompt)
    },

    handleGameAnswer(content: string) {
      const conversation = this.currentConversation
      if (!conversation?.game) return

      if (/退出|不玩了|结束/.test(content)) {
        this.exitGame()
        return
      }

      const userMessage = createMessage('user', content)
      const correct = judgeGameAnswer(
        conversation.game.type,
        conversation.game.questionIndex,
        content,
      )
      const question = getGameQuestion(
        conversation.game.type,
        conversation.game.questionIndex,
      )
      const gameDefinition = GAME_DEFINITIONS[conversation.game.type]
      const nextIndex =
        (conversation.game.questionIndex + 1) % gameDefinition.questions.length
      const nextQuestion = getGameQuestion(conversation.game.type, nextIndex)

      const nextGame: GameSession = {
        ...conversation.game,
        questionIndex: correct ? nextIndex : conversation.game.questionIndex,
        streak: correct ? conversation.game.streak + 1 : 0,
        correctCount: correct
          ? conversation.game.correctCount + 1
          : conversation.game.correctCount,
      }

      this.conversations = updateConversation(
        this.conversations,
        conversation.id,
        (item) => ({
          ...appendMessage(item, userMessage),
          game: nextGame,
        }),
      )

      const reply = correct
        ? `答对了，是「${question.answerText}」。${
            nextGame.streak >= 2 ? `连对 ${nextGame.streak} 个。` : ''
          }${nextQuestion.prompt}`
        : `还差点，${question.hint}。再想想？`

      this.streamAssistantMessage(conversation.id, reply)
    },

    sendMessage(content: string) {
      const text = content.trim()
      const conversation = this.currentConversation
      if (!text || !conversation || this.streaming) return

      if (conversation.game) {
        this.handleGameAnswer(text)
        return
      }

      const gameAliases: Array<[RegExp, GameType]> = [
        [/猜谜|谜语/, 'riddle'],
        [/歇后语/, 'idiom'],
        [/接下句|补诗/, 'poemNext'],
        [/飞花令/, 'poemChain'],
        [/急转弯/, 'brain'],
      ]
      const requestedGame = gameAliases.find(([regex]) => regex.test(text))?.[1]

      if (requestedGame) {
        const userMessage = createMessage('user', text)
        this.conversations = updateConversation(
          this.conversations,
          conversation.id,
          (item) => appendMessage(item, userMessage),
        )
        this.beginGame(requestedGame)
        return
      }

      const userMessage = createMessage('user', text)
      const shouldRename =
        conversation.title === getAssistant(conversation.assistantKey).name
      const reply = generateMockReply(
        conversation.assistantKey,
        conversation.persona,
        text,
      )

      this.conversations = updateConversation(
        this.conversations,
        conversation.id,
        (item) => {
          const withMessage = appendMessage(item, userMessage)
          return shouldRename
            ? { ...withMessage, title: makeTitle(text) }
            : withMessage
        },
      )

      this.streamAssistantMessage(conversation.id, reply)
    },

    startGame(type: GameType) {
      this.beginGame(type)
    },

    exitGame() {
      const conversation = this.currentConversation
      if (!conversation?.game) return
      const count = conversation.game.correctCount
      const message = createMessage('assistant', `行，不玩了。这局猜对 ${count} 个。`)
      this.conversations = updateConversation(
        this.conversations,
        conversation.id,
        (item) => ({
          ...appendMessage(item, message),
          game: null,
        }),
      )
    },

    stopStreaming() {
      if (streamTimer !== null) {
        window.clearInterval(streamTimer)
        streamTimer = null
      }
      const streaming = this.streaming
      if (!streaming) return
      this.conversations = updateConversation(
        this.conversations,
        streaming.conversationId,
        (conversation) =>
          replaceMessage(conversation, streaming.messageId, (message) => ({
            ...message,
            content: message.content || '（已停止生成）',
            status: 'cancelled',
          })),
      )
      this.streaming = null
    },

    resetDemoData() {
      if (streamTimer !== null) {
        window.clearInterval(streamTimer)
        streamTimer = null
      }
      this.$patch(createInitialState())
    },
  },
})
