import { defineStore } from 'pinia'
import { ApiError } from '../services/http'
import { conversationsApi, type AIConfigPatch } from '../services/conversations'
import { gamesApi } from '../services/games'
import { messagesApi, normalizeMessage } from '../services/messages'
import type {
  AIConfig,
  AssistantKey,
  ChatMessage,
  ConversationDetail,
  ConversationSummary,
  GameType,
  MessagePage,
  StreamingState,
} from '../types/chat'

let streamController: AbortController | null = null
let configTimer: number | null = null

export interface ChatState {
  conversations: ConversationSummary[]
  currentId: string | null
  currentConversation: ConversationDetail | null
  loadingConversations: boolean
  loadingConversation: boolean
  loadingOlder: boolean
  error: string
  messageError: string
  messagesHasMore: boolean
  nextCursor: string | null
  streaming: StreamingState | null
  sending: boolean
  sidebarOpen: boolean
  configOpen: boolean
  configSaving: boolean
  configError: string
  titleSaving: boolean
  titleError: string
  gameLoading: boolean
  drafts: Record<string, string>
}

function createClientId(): string {
  if (typeof crypto !== 'undefined' && 'randomUUID' in crypto) {
    return crypto.randomUUID()
  }
  return `${Date.now()}_${Math.random().toString(16).slice(2)}`
}

function createLocalMessage(
  role: ChatMessage['role'],
  content: string,
  kind: ChatMessage['kind'] = 'chat',
  status: ChatMessage['status'] = 'completed',
  clientMessageId: string | null = null,
): ChatMessage {
  return {
    id: `local_${createClientId()}`,
    role,
    kind,
    content,
    status,
    createdAt: Date.now(),
    clientMessageId,
  }
}

function sortMessages(items: ChatMessage[]): ChatMessage[] {
  return [...items].sort((a, b) => a.createdAt - b.createdAt)
}

function mergeMessages(existing: ChatMessage[], incoming: ChatMessage[]): ChatMessage[] {
  const result = [...existing]

  for (const message of incoming) {
    const index = result.findIndex(
      (item) =>
        item.id === message.id ||
        (message.clientMessageId && item.clientMessageId === message.clientMessageId),
    )
    if (index >= 0) result[index] = message
    else result.push(message)
  }

  return sortMessages(result)
}

function summaryFromDetail(detail: ConversationDetail): ConversationSummary {
  const lastMessage = detail.messages.at(-1)
  return {
    id: detail.id,
    title: detail.title,
    assistantKey: detail.assistantKey,
    status: detail.status,
    lastMessageAt: lastMessage?.createdAt ?? detail.lastMessageAt,
    messagePreview: lastMessage?.content.slice(0, 80) ?? detail.messagePreview,
    createdAt: detail.createdAt,
    updatedAt: Math.max(detail.updatedAt, lastMessage?.createdAt ?? 0),
  }
}

function configPatch(config: AIConfig): AIConfigPatch {
  return {
    version: config.version,
    aiName: config.aiName,
    userName: config.userName,
    toneTemplateId: config.toneTemplateId,
    toneKey: config.toneKey,
    toneText: config.toneText,
    maxReplyLen: config.maxReplyLen,
  }
}

function gameTypeFromText(text: string): GameType | null {
  const aliases: Array<[RegExp, GameType]> = [
    [/猜谜|谜语/, 'riddle'],
    [/歇后语/, 'idiom'],
    [/接下句|补诗/, 'poemNext'],
    [/飞花令/, 'poemChain'],
    [/急转弯/, 'brain'],
  ]
  return aliases.find(([pattern]) => pattern.test(text))?.[1] ?? null
}

export const useChatStore = defineStore('chat', {
  state: (): ChatState => ({
    conversations: [],
    currentId: null,
    currentConversation: null,
    loadingConversations: false,
    loadingConversation: false,
    loadingOlder: false,
    error: '',
    messageError: '',
    messagesHasMore: false,
    nextCursor: null,
    streaming: null,
    sending: false,
    sidebarOpen: false,
    configOpen: false,
    configSaving: false,
    configError: '',
    titleSaving: false,
    titleError: '',
    gameLoading: false,
    drafts: {},
  }),

  getters: {
    sortedConversations(state): ConversationSummary[] {
      return [...state.conversations].sort(
        (a, b) =>
          (b.lastMessageAt ?? b.updatedAt) - (a.lastMessageAt ?? a.updatedAt),
      )
    },
  },

  actions: {
    async loadConversations() {
      this.loadingConversations = true
      this.error = ''
      try {
        this.conversations = await conversationsApi.list()
      } catch (error) {
        this.error = error instanceof Error ? error.message : '会话列表加载失败'
        throw error
      } finally {
        this.loadingConversations = false
      }
    },

    async loadConversation(id: string, force = false) {
      if (!force && this.currentConversation?.id === id) return
      if (this.currentId && this.currentId !== id) this.stopStreaming()

      await this.flushConfig()
      this.loadingConversation = true
      this.error = ''
      this.messageError = ''
      this.configError = ''
      this.titleError = ''
      this.currentId = id

      try {
        const [detail, messagePage, activeGame] = await Promise.all([
          conversationsApi.get(id),
          messagesApi.list(id, { limit: 50 }),
          Promise.resolve({} as any)
          // gamesApi.getActive(id),
        ])

        detail.messages = mergeMessages(detail.messages, messagePage.list)
        detail.game = activeGame
        this.currentConversation = detail
        this.messagesHasMore = messagePage.hasMore
        this.nextCursor = messagePage.nextCursor
        this.upsertSummary(summaryFromDetail(detail))
      } catch (error) {
        this.currentConversation = null
        this.error = error instanceof Error ? error.message : '会话加载失败'
        throw error
      } finally {
        this.loadingConversation = false
      }
    },

    async createConversation(assistantKey: AssistantKey, title?: string): Promise<string> {
      this.error = ''
      try {
        const detail = await conversationsApi.create(assistantKey, title)
        console.log(detail, '======')
        this.currentConversation = detail
        this.currentId = detail.id
        this.messagesHasMore = false
        this.nextCursor = null
        this.drafts[detail.id] = ''
        this.upsertSummary(summaryFromDetail(detail))
        this.sidebarOpen = false
        this.configOpen = false
        return detail.id
      } catch (error) {
        console.log(error, '=======')
        this.error = error instanceof Error ? error.message : '创建会话失败'
        throw error
      }
    },

    async removeConversation(id: string): Promise<string | null> {
      this.error = ''
      try {
        await conversationsApi.remove(id)
        this.conversations = this.conversations.filter((item) => item.id !== id)

        if (this.currentId !== id) return this.currentId

        this.clearCurrent()
        return this.sortedConversations[0]?.id ?? null
      } catch (error) {
        this.error = error instanceof Error ? error.message : '删除会话失败'
        throw error
      }
    },

    async archiveConversation(id: string): Promise<string | null> {
      this.error = ''
      try {
        await conversationsApi.update(id, { status: 'archived' })
        this.conversations = this.conversations.filter((item) => item.id !== id)

        if (this.currentId !== id) return this.currentId

        this.clearCurrent()
        return this.sortedConversations[0]?.id ?? null
      } catch (error) {
        this.error = error instanceof Error ? error.message : '归档会话失败'
        throw error
      }
    },

    async renameConversation(id: string, title: string) {
      const normalized = title.trim()
      if (!normalized) {
        this.titleError = '会话标题不能为空'
        return
      }

      this.titleSaving = true
      this.titleError = ''
      try {
        const updated = await conversationsApi.update(id, { title: normalized })
        const existing =
          this.conversations.find((item) => item.id === id) ??
          (this.currentConversation?.id === id
            ? summaryFromDetail(this.currentConversation)
            : null)

        if (existing) {
          const merged: ConversationSummary = {
            ...existing,
            title: updated.title,
            status: updated.status ?? existing.status,
            titleSource: 'user',
            updatedAt: updated.updatedAt,
          }
          this.conversations = this.conversations.some((item) => item.id === id)
            ? this.conversations.map((item) => (item.id === id ? merged : item))
            : [merged, ...this.conversations]
        }

        if (this.currentConversation?.id === id) {
          this.currentConversation.title = updated.title
          this.currentConversation.titleSource = 'user'
          this.currentConversation.updatedAt = updated.updatedAt
        }
      } catch (error) {
        this.titleError = error instanceof Error ? error.message : '会话标题修改失败'
        throw error
      } finally {
        this.titleSaving = false
      }
    },

    clearCurrent() {
      if (this.currentId) this.stopStreaming()
      this.currentId = null
      this.currentConversation = null
      this.messagesHasMore = false
      this.nextCursor = null
      this.configError = ''
      this.titleError = ''
      this.messageError = ''
      this.sidebarOpen = false
      this.configOpen = false
    },

    async loadOlderMessages() {
      const conversation = this.currentConversation
      if (!conversation || !this.messagesHasMore || this.loadingOlder) return

      this.loadingOlder = true
      try {
        const page: MessagePage = await messagesApi.list(conversation.id, {
          cursor: this.nextCursor,
          limit: 50,
        })
        conversation.messages = mergeMessages(conversation.messages, page.list)
        this.messagesHasMore = page.hasMore
        this.nextCursor = page.nextCursor
      } catch (error) {
        this.messageError =
          error instanceof Error ? error.message : '更早消息加载失败'
      } finally {
        this.loadingOlder = false
      }
    },

    updatePersona(patch: Partial<AIConfig>) {
      const conversation = this.currentConversation
      if (!conversation) return

      conversation.aiConfig = { ...conversation.aiConfig, ...patch }
      this.configError = ''
      this.scheduleConfigSave()
    },

    scheduleConfigSave() {
      if (configTimer !== null) window.clearTimeout(configTimer)
      configTimer = window.setTimeout(() => {
        configTimer = null
        void this.saveAIConfig()
      }, 500)
    },

    async flushConfig() {
      if (configTimer === null) return
      window.clearTimeout(configTimer)
      configTimer = null
      await this.saveAIConfig()
    },

    async saveAIConfig() {
      const conversation = this.currentConversation
      if (!conversation || this.configSaving) return

      this.configSaving = true
      this.configError = ''
      const conversationId = conversation.id
      try {
        const updated = await conversationsApi.updateAIConfig(
          conversationId,
          configPatch(conversation.aiConfig),
        )
        if (this.currentConversation?.id === conversationId) {
          this.currentConversation.aiConfig = updated
        }
      } catch (error) {
        if (error instanceof ApiError && error.status === 409) {
          this.configError = '配置已在其他页面修改，请刷新后重试'
        } else {
          this.configError = error instanceof Error ? error.message : 'AI 配置保存失败'
        }
      } finally {
        this.configSaving = false
      }
    },

    async resetPersona() {
      const conversation = this.currentConversation
      if (!conversation) return

      await this.flushConfig()
      this.configSaving = true
      this.configError = ''
      try {
        conversation.aiConfig = await conversationsApi.resetAIConfig(conversation.id)
      } catch (error) {
        this.configError = error instanceof Error ? error.message : '恢复默认配置失败'
      } finally {
        this.configSaving = false
      }
    },

    stopStreaming() {
      streamController?.abort()
      streamController = null

      const conversation = this.currentConversation
      const streaming = this.streaming
      if (conversation && streaming && streaming.conversationId === conversation.id) {
        conversation.messages = conversation.messages.map((message) =>
          message.id === streaming.assistantMessageId
            ? { ...message, status: 'cancelled' }
            : message,
        )
      }
      this.streaming = null
      this.sending = false
    },

    async sendMessage(content: string) {
      const text = content.trim()
      const conversation = this.currentConversation
      if (!text || !conversation || this.sending) return

      this.clearDraft(conversation.id)
      this.messageError = ''

      if (conversation.game?.status === 'active') {
        await this.submitGameAnswer(text)
        return
      }

      const requestedGame = gameTypeFromText(text)
      if (requestedGame) {
        await this.startGame(requestedGame)
        return
      }

      const clientMessageId = createClientId()
      const optimistic = createLocalMessage(
        'user',
        text,
        'chat',
        'pending',
        clientMessageId,
      )
      conversation.messages = mergeMessages(conversation.messages, [optimistic])
      this.refreshCurrentSummary()
      this.sending = true
      this.streaming = {
        conversationId: conversation.id,
        userMessageId: optimistic.id,
        assistantMessageId: null,
      }

      streamController = new AbortController()

      try {
        await messagesApi.stream(
          conversation.id,
          { clientMessageId, content: text },
          {
            onMeta: (meta) => {
              if (this.currentConversation?.id !== conversation.id) return
              conversation.messages = conversation.messages.map((message) =>
                message.id === optimistic.id
                  ? {
                      ...message,
                      id: meta.userMessageId,
                      status: 'completed',
                    }
                  : message,
              )

              if (
                meta.assistantMessageId &&
                !conversation.messages.some(
                  (message) => message.id === meta.assistantMessageId,
                )
              ) {
                conversation.messages.push(
                  createLocalMessage(
                    'assistant',
                    '',
                    'chat',
                    'streaming',
                  ),
                )
                const placeholder = conversation.messages.at(-1)!
                placeholder.id = meta.assistantMessageId
              }
              if (this.streaming) {
                this.streaming.userMessageId = meta.userMessageId
                this.streaming.assistantMessageId = meta.assistantMessageId
              }
            },
            onDelta: (delta) => {
              if (this.currentConversation?.id !== conversation.id) return
              const assistantId = this.streaming?.assistantMessageId
              if (!assistantId) return
              conversation.messages = conversation.messages.map((message) =>
                message.id === assistantId
                  ? { ...message, content: message.content + delta, status: 'streaming' }
                  : message,
              )
            },
            onDone: (done) => {
              if (this.currentConversation?.id !== conversation.id) return
              conversation.messages = conversation.messages.map((message) =>
                message.id === done.messageId
                  ? { ...message, status: done.status }
                  : message,
              )
              this.refreshCurrentSummary()
            },
            onSnapshot: (payload) => {
              this.applyMessageSnapshot(conversation.id, payload, clientMessageId)
            },
          },
          streamController.signal,
        )
      } catch (error) {
        if (error instanceof DOMException && error.name === 'AbortError') {
          return
        }

        const assistantId = this.streaming?.assistantMessageId
        if (assistantId) {
          conversation.messages = conversation.messages.map((message) =>
            message.id === assistantId
              ? {
                  ...message,
                  status: 'failed',
                  content: message.content || '回复生成失败，请稍后重试。',
                }
              : message,
          )
        } else {
          conversation.messages.push(
            createLocalMessage(
              'assistant',
              '回复生成失败，请稍后重试。',
              'chat',
              'failed',
            ),
          )
        }
        this.messageError = error instanceof Error ? error.message : '消息发送失败'
      } finally {
        streamController = null
        this.streaming = null
        this.sending = false
        this.refreshCurrentSummary()
      }
    },

    applyMessageSnapshot(
      conversationId: string,
      payload: unknown,
      clientMessageId: string,
    ) {
      const conversation = this.currentConversation
      if (!conversation || conversation.id !== conversationId) return
      const data = payload as {
        userMessage?: unknown
        assistantMessage?: unknown
        messages?: unknown[]
      }

      const incoming: ChatMessage[] = []
      if (data.messages) {
        incoming.push(
          ...data.messages.map((item) =>
            normalizeMessage(item as Parameters<typeof normalizeMessage>[0]),
          ),
        )
      }
      if (data.userMessage) {
        incoming.push(
          normalizeMessage(
            data.userMessage as Parameters<typeof normalizeMessage>[0],
          ),
        )
      }
      if (data.assistantMessage) {
        incoming.push(
          normalizeMessage(
            data.assistantMessage as Parameters<typeof normalizeMessage>[0],
          ),
        )
      }

      const localUser = conversation.messages.find(
        (message) => message.clientMessageId === clientMessageId,
      )
      if (localUser && incoming.length) {
        conversation.messages = conversation.messages.filter(
          (message) => message.id !== localUser.id,
        )
      }
      conversation.messages = mergeMessages(conversation.messages, incoming)
      this.refreshCurrentSummary()
    },

    async startGame(type: GameType) {
      const conversation = this.currentConversation
      if (!conversation || conversation.game?.status === 'active' || this.gameLoading) {
        return
      }

      this.gameLoading = true
      this.messageError = ''
      try {
        const result = await gamesApi.start(conversation.id, type)
        conversation.game = result.gameSession
        conversation.messages = mergeMessages(conversation.messages, result.messages)
        this.refreshCurrentSummary()
        this.configOpen = false
      } catch (error) {
        this.messageError = error instanceof Error ? error.message : '游戏启动失败'
      } finally {
        this.gameLoading = false
      }
    },

    async submitGameAnswer(answer: string) {
      const conversation = this.currentConversation
      const game = conversation?.game
      if (!conversation || !game || game.status !== 'active' || this.gameLoading) {
        return
      }

      const clientMessageId = createClientId()
      const optimistic = createLocalMessage(
        'user',
        answer,
        'gameAnswer',
        'pending',
        clientMessageId,
      )
      conversation.messages = mergeMessages(conversation.messages, [optimistic])
      this.gameLoading = true
      this.messageError = ''

      try {
        const result = await gamesApi.answer(game.id, {
          clientMessageId,
          answer,
        })
        conversation.game = result.gameSession
        if (result.messages.length) {
          conversation.messages = mergeMessages(conversation.messages, result.messages)
        } else {
          conversation.messages = conversation.messages.map((message) =>
            message.clientMessageId === clientMessageId
              ? { ...message, status: 'completed' }
              : message,
          )
          conversation.messages.push(
            createLocalMessage(
              'assistant',
              result.isCorrect
                ? `答对了${result.correctAnswer ? `，答案是「${result.correctAnswer}」` : ''}。`
                : `还差一点，答案是「${result.correctAnswer ?? '再想想'}」。`,
              'gameResult',
            ),
          )
          if (result.nextRound) {
            conversation.messages.push(
              createLocalMessage(
                'assistant',
                result.nextRound.promptText,
                'gameQuestion',
              ),
            )
          }
        }
        this.refreshCurrentSummary()
      } catch (error) {
        conversation.messages = conversation.messages.map((message) =>
          message.clientMessageId === clientMessageId
            ? { ...message, status: 'failed' }
            : message,
        )
        this.messageError = error instanceof Error ? error.message : '答案提交失败'
      } finally {
        this.gameLoading = false
      }
    },

    async requestGameHint() {
      const conversation = this.currentConversation
      const game = conversation?.game
      if (!conversation || !game || game.status !== 'active' || this.gameLoading) {
        return
      }

      this.gameLoading = true
      this.messageError = ''
      try {
        const result = await gamesApi.hint(game.id)
        conversation.game = result.gameSession
        if (result.messages.length) {
          conversation.messages = mergeMessages(conversation.messages, result.messages)
        } else {
          conversation.messages.push(
            createLocalMessage('assistant', result.hintText, 'gameHint'),
          )
        }
        this.refreshCurrentSummary()
      } catch (error) {
        this.messageError = error instanceof Error ? error.message : '提示获取失败'
      } finally {
        this.gameLoading = false
      }
    },

    async exitGame() {
      const conversation = this.currentConversation
      const game = conversation?.game
      if (!conversation || !game || this.gameLoading) return

      this.gameLoading = true
      this.messageError = ''
      try {
        const result = await gamesApi.end(game.id)
        conversation.messages = mergeMessages(conversation.messages, result.messages)
        conversation.game = null
        this.refreshCurrentSummary()
      } catch (error) {
        this.messageError = error instanceof Error ? error.message : '退出游戏失败'
      } finally {
        this.gameLoading = false
      }
    },

    setDraft(conversationId: string, text: string) {
      this.drafts[conversationId] = text
    },

    clearDraft(conversationId: string) {
      this.drafts[conversationId] = ''
    },

    refreshCurrentSummary() {
      if (!this.currentConversation) return
      this.currentConversation.updatedAt = Date.now()
      this.upsertSummary(summaryFromDetail(this.currentConversation))
    },

    upsertSummary(summary: ConversationSummary) {
      const exists = this.conversations.some((item) => item.id === summary.id)
      this.conversations = exists
        ? this.conversations.map((item) => (item.id === summary.id ? summary : item))
        : [summary, ...this.conversations]
    },
  },
})
