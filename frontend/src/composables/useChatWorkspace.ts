import { computed, inject, provide, reactive, ref, type InjectionKey } from 'vue'
import {
  createConversation as createConversationRequest,
  deleteConversation as deleteConversationRequest,
  getConversation,
  listConversations as listConversationRequest,
  resetAIConfig,
  updateAIConfig,
  updateConversation,
  type AIConfigPatch,
} from '../api/conversations'
import {
  endGame,
  getActiveGame,
  requestGameHint as requestGameHintRequest,
  startGame as startGameRequest,
  submitGameAnswer as submitGameAnswerRequest,
} from '../api/games'
import { listMessages } from '../api/messages'
import { ErrorCode } from '../api/errorCodes'
import { ApiError } from '../services/http'
import { messageTransport } from '../transports/messageTransport'
import type {
  AIConfig,
  AssistantKey,
  ChatMessage,
  ConversationDetail,
  ConversationSummary,
  GameType,
  MessagePage,
  MessageStreamHandlers,
} from '../types/chat'

function createClientId(): string {
  if (typeof crypto !== 'undefined' && 'randomUUID' in crypto) {
    return crypto.randomUUID()
  }
  return `${Date.now()}_${Math.random().toString(16).slice(2)}`
}

function isAbortError(error: unknown): boolean {
  return (
    typeof error === 'object' &&
    error !== null &&
    'name' in error &&
    error.name === 'AbortError'
  )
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
    titleSource: detail.titleSource,
    titleGeneratedAt: detail.titleGeneratedAt,
    lastMessageAt: lastMessage?.createdAt ?? detail.lastMessageAt,
    messagePreview: lastMessage?.content.slice(0, 80) ?? detail.messagePreview,
    createdAt: detail.createdAt,
    updatedAt: detail.updatedAt,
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

export function useChatWorkspace() {
  let configTimer: number | null = null

  const conversations = ref<ConversationSummary[]>([])
  const currentId = ref<string | null>(null)
  const currentConversation = ref<ConversationDetail | null>(null)
  const loadingConversations = ref(false)
  const loadingConversation = ref(false)
  const loadingOlder = ref(false)
  const error = ref('')
  const messageError = ref('')
  const messagesHasMore = ref(false)
  const nextCursor = ref<string | null>(null)
  const sending = ref(false)
  const sidebarOpen = ref(false)
  const configOpen = ref(false)
  const configSaving = ref(false)
  const configError = ref('')
  const titleSaving = ref(false)
  const titleError = ref('')
  const gameLoading = ref(false)
  const drafts = ref<Record<string, string>>({})
  // 只有 SSE transport 支持真正中断模型流；同步版仍显示 loading。
  const canStopStreaming = messageTransport.supportsStop
  let activeAbortController: AbortController | null = null

  // 列表顺序只由后端加载结果和明确的“新消息置顶”动作决定，点击会话不会重排。
  const sortedConversations = computed(() => conversations.value)

  async function loadConversations() {
    loadingConversations.value = true
    error.value = ''
    try {
      conversations.value = await listConversationRequest()
    } catch (err) {
      error.value = err instanceof Error ? err.message : '会话列表加载失败'
      throw err
    } finally {
      loadingConversations.value = false
    }
  }

  function highlightConversation(id: string) {
    if (currentConversation.value?.id !== id) {
      loadingConversation.value = true
    }
    currentId.value = id
    sidebarOpen.value = false
    configOpen.value = false
  }

  async function loadConversation(id: string, force = false) {
    if (!force && currentConversation.value?.id === id) return
    await flushConfig()
    loadingConversation.value = true
    error.value = ''
    messageError.value = ''
    configError.value = ''
    titleError.value = ''
    currentId.value = id

    try {
      const [detail, messagePage, activeGame] = await Promise.all([
        getConversation(id),
        listMessages(id, { limit: 50 }),
        getActiveGame(id),
      ])

      detail.messages = mergeMessages(detail.messages, messagePage.list)
      detail.game = activeGame
      currentConversation.value = detail
      messagesHasMore.value = messagePage.hasMore
      nextCursor.value = messagePage.nextCursor

      if (!conversations.value.some((item) => item.id === id)) {
        conversations.value = [summaryFromDetail(detail), ...conversations.value]
      } else {
        // 仅原地同步展示字段，不改变列表位置。
        conversations.value = conversations.value.map((item) =>
          item.id === id
            ? {
                ...item,
                title: detail.title,
                status: detail.status,
                titleSource: detail.titleSource,
                titleGeneratedAt: detail.titleGeneratedAt,
                messagePreview: detail.messagePreview ?? item.messagePreview,
              }
            : item,
        )
      }
    } catch (err) {
      currentConversation.value = null
      error.value = err instanceof Error ? err.message : '会话加载失败'
      throw err
    } finally {
      loadingConversation.value = false
    }
  }

  async function createConversation(
    assistantKey: AssistantKey,
    title?: string,
  ): Promise<string> {
    error.value = ''
    try {
      const detail = await createConversationRequest(assistantKey, title)
      currentConversation.value = detail
      currentId.value = detail.id
      messagesHasMore.value = false
      nextCursor.value = null
      drafts.value[detail.id] = ''
      conversations.value = [
        summaryFromDetail(detail),
        ...conversations.value.filter((item) => item.id !== detail.id),
      ]
      sidebarOpen.value = false
      configOpen.value = false
      return detail.id
    } catch (err) {
      error.value = err instanceof Error ? err.message : '创建会话失败'
      throw err
    }
  }

  async function removeConversation(id: string): Promise<string | null> {
    error.value = ''
    try {
      await deleteConversationRequest(id)
      conversations.value = conversations.value.filter((item) => item.id !== id)

      if (currentId.value !== id) return currentId.value

      clearCurrent()
      return conversations.value[0]?.id ?? null
    } catch (err) {
      error.value = err instanceof Error ? err.message : '删除会话失败'
      throw err
    }
  }

  async function archiveConversation(id: string): Promise<string | null> {
    error.value = ''
    try {
      await updateConversation(id, { status: 'archived' })
      conversations.value = conversations.value.filter((item) => item.id !== id)

      if (currentId.value !== id) return currentId.value

      clearCurrent()
      return conversations.value[0]?.id ?? null
    } catch (err) {
      error.value = err instanceof Error ? err.message : '归档会话失败'
      throw err
    }
  }

  async function renameConversation(id: string, title: string) {
    const normalized = title.trim()
    if (!normalized) {
      titleError.value = '会话标题不能为空'
      return
    }

    titleSaving.value = true
    titleError.value = ''
    try {
      const updated = await updateConversation(id, { title: normalized })
      const existing =
        conversations.value.find((item) => item.id === id) ??
        (currentConversation.value?.id === id
          ? summaryFromDetail(currentConversation.value)
          : null)

      if (existing) {
        const merged: ConversationSummary = {
          ...existing,
          title: updated.title || normalized,
          status: updated.status ?? existing.status,
          titleSource: 'user',
          updatedAt: updated.updatedAt,
        }
        conversations.value = conversations.value.some((item) => item.id === id)
          ? conversations.value.map((item) => (item.id === id ? merged : item))
          : [merged, ...conversations.value]
      }

      if (currentConversation.value?.id === id) {
        currentConversation.value.title = updated.title || normalized
        currentConversation.value.titleSource = 'user'
        currentConversation.value.updatedAt = updated.updatedAt
      }
    } catch (err) {
      titleError.value = err instanceof Error ? err.message : '会话标题修改失败'
      throw err
    } finally {
      titleSaving.value = false
    }
  }

  function clearCurrent() {
    currentId.value = null
    currentConversation.value = null
    messagesHasMore.value = false
    nextCursor.value = null
    configError.value = ''
    titleError.value = ''
    messageError.value = ''
    sidebarOpen.value = false
    configOpen.value = false
  }

  async function loadOlderMessages() {
    const conversation = currentConversation.value
    if (!conversation || !messagesHasMore.value || loadingOlder.value) return

    loadingOlder.value = true
    try {
      const page: MessagePage = await listMessages(conversation.id, {
        cursor: nextCursor.value,
        limit: 50,
      })
      conversation.messages = mergeMessages(conversation.messages, page.list)
      messagesHasMore.value = page.hasMore
      nextCursor.value = page.nextCursor
    } catch (err) {
      messageError.value =
        err instanceof Error ? err.message : '更早消息加载失败'
    } finally {
      loadingOlder.value = false
    }
  }

  function updatePersona(patch: Partial<AIConfig>) {
    const conversation = currentConversation.value
    if (!conversation) return

    conversation.aiConfig = { ...conversation.aiConfig, ...patch }
    configError.value = ''
    scheduleConfigSave()
  }

  function scheduleConfigSave() {
    if (configTimer !== null) window.clearTimeout(configTimer)
    configTimer = window.setTimeout(() => {
      configTimer = null
      void saveAIConfig()
    }, 500)
  }

  async function flushConfig() {
    if (configTimer === null) return
    window.clearTimeout(configTimer)
    configTimer = null
    await saveAIConfig()
  }

  async function saveAIConfig() {
    const conversation = currentConversation.value
    if (!conversation || configSaving.value) return

    configSaving.value = true
    configError.value = ''
    const conversationId = conversation.id
    try {
      const updated = await updateAIConfig(
        conversationId,
        configPatch(conversation.aiConfig),
      )
      if (currentConversation.value?.id === conversationId) {
        currentConversation.value.aiConfig = updated
      }
    } catch (err) {
      if (
        err instanceof ApiError &&
        (err.code === ErrorCode.VERSION_CONFLICT || err.status === 409)
      ) {
        configError.value = '配置已在其他页面修改，请刷新后重试'
      } else {
        configError.value = err instanceof Error ? err.message : 'AI 配置保存失败'
      }
    } finally {
      configSaving.value = false
    }
  }

  async function resetPersona() {
    const conversation = currentConversation.value
    if (!conversation) return

    await flushConfig()
    configSaving.value = true
    configError.value = ''
    try {
      conversation.aiConfig = await resetAIConfig(conversation.id)
    } catch (err) {
      configError.value = err instanceof Error ? err.message : '恢复默认配置失败'
    } finally {
      configSaving.value = false
    }
  }

  async function sendMessage(content: string) {
    const text = content.trim()
    const conversation = currentConversation.value
    if (!text || !conversation || sending.value) return

    clearDraft(conversation.id)
    messageError.value = ''

    if (conversation.game?.status === 'active') {
      await submitGameAnswer(text)
      return
    }

    const requestedGame = gameTypeFromText(text)
    if (requestedGame) {
      await startGame(requestedGame)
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
    sending.value = true
    refreshCurrentSummary()

    const controller = new AbortController()
    activeAbortController = controller
    let activeAssistantId: string | null = null

    /**
     * 工作区只认识“增量回调”，不认识 SSE 字符或 URL。
     * 同步 transport 不会调用这些回调；SSE transport 会按事件触发。
     */
    const callbacks: MessageStreamHandlers = {
      onMeta(meta) {
        activeAssistantId = meta.assistantMessageId

        // 把本地临时用户消息换成服务端真实 ID，但不改变它在列表中的位置。
        conversation.messages = conversation.messages.map((message) =>
          message.id === optimistic.id ||
          message.clientMessageId === clientMessageId
            ? {
                ...message,
                id: meta.userMessageId,
                status: 'completed',
              }
            : message,
        )

        // SSE 在收到 meta 后才具备 assistant 占位消息；
        // 同步链路会在请求结束时一次性拿到完整的 assistantMessage。
        conversation.messages = mergeMessages(conversation.messages, [
          {
            id: meta.assistantMessageId,
            role: 'assistant',
            kind: 'chat',
            content: '',
            status: 'streaming',
            createdAt: Date.now(),
            clientMessageId: null,
          },
        ])

        if (currentConversation.value?.id === conversation.id) {
          refreshCurrentSummary()
        }
      },

      onDelta(delta) {
        if (!activeAssistantId) return
        conversation.messages = conversation.messages.map((message) =>
          message.id === activeAssistantId
            ? {
                ...message,
                content: message.content + delta,
                status: 'streaming',
              }
            : message,
        )
      },

      onDone(done) {
        conversation.messages = conversation.messages.map((message) =>
          message.id === done.messageId
            ? { ...message, status: done.status }
            : message,
        )
      },
    }

    try {
      const result = await messageTransport.send(
        {
          conversationId: conversation.id,
          clientMessageId,
          content: text,
        },
        callbacks,
        controller.signal,
      )

      // 同步链路没有 onMeta，这里统一清理临时消息并合并服务端结果；
      // SSE 链路也走同一条收尾，保证两条链路的最终状态一致。
      conversation.messages = conversation.messages.filter(
        (message) => message.id !== optimistic.id,
      )
      conversation.messages = mergeMessages(conversation.messages, [
        result.userMessage,
        result.assistantMessage,
      ])
    } catch (err) {
      if (isAbortError(err)) {
        // 用户点击“停止生成”不是失败：
        // 用户消息已经提交成功，assistant 保留已生成的部分并标记 cancelled。
        conversation.messages = conversation.messages.map((message) => {
          if (
            message.id === optimistic.id ||
            message.clientMessageId === clientMessageId
          ) {
            return { ...message, status: 'completed' }
          }
          if (activeAssistantId && message.id === activeAssistantId) {
            return { ...message, status: 'cancelled' }
          }
          return message
        })
        messageError.value = ''
      } else {
        messageError.value =
          err instanceof Error ? err.message : '消息发送失败'
        const errorData =
          err instanceof ApiError &&
          err.data &&
          typeof err.data === 'object'
            ? (err.data as Record<string, unknown>)
            : null

        if (errorData?.persisted === true) {
          const userMessageId =
            typeof errorData.userMessageId === 'string'
              ? errorData.userMessageId
              : null
          const assistantMessageId =
            typeof errorData.assistantMessageId === 'string'
              ? errorData.assistantMessageId
              : activeAssistantId
          const errorMetadata = {
            errorCode:
              typeof errorData.code === 'number'
                ? errorData.code
                : err instanceof ApiError
                  ? err.code
                  : undefined,
            message:
              err instanceof Error ? err.message : '消息发送失败',
          }

          conversation.messages = conversation.messages.map((message) => {
            if (
              message.id === optimistic.id ||
              message.clientMessageId === clientMessageId
            ) {
              return {
                ...message,
                id: userMessageId ?? message.id,
                status: 'completed',
              }
            }
            if (
              assistantMessageId &&
              (message.id === assistantMessageId ||
                message.id === activeAssistantId)
            ) {
              return {
                ...message,
                id: assistantMessageId,
                status: 'failed',
                metadata: errorMetadata,
              }
            }
            return message
          })

          if (
            assistantMessageId &&
            !conversation.messages.some(
              (message) => message.id === assistantMessageId,
            )
          ) {
            conversation.messages = mergeMessages(conversation.messages, [
              {
                id: assistantMessageId,
                role: 'assistant',
                kind: 'chat',
                content: '',
                status: 'failed',
                createdAt: Date.now(),
                clientMessageId: null,
                metadata: errorMetadata,
              },
            ])
          }
        } else {
          conversation.messages = conversation.messages.filter(
            (message) => message.id !== optimistic.id,
          )
          setDraft(conversation.id, text)
        }
      }
    } finally {
      if (activeAbortController === controller) {
        activeAbortController = null
      }
      sending.value = false
      if (currentConversation.value?.id === conversation.id) {
        refreshCurrentSummary()
      }
    }
  }

  async function startGame(type: GameType) {
    const conversation = currentConversation.value
    if (
      !conversation ||
      conversation.game?.status === 'active' ||
      gameLoading.value
    ) {
      return
    }

    gameLoading.value = true
    messageError.value = ''
    try {
      const result = await startGameRequest(conversation.id, type)
      conversation.game = result.gameSession
      conversation.messages = mergeMessages(conversation.messages, result.messages)
      refreshCurrentSummary()
      configOpen.value = false
    } catch (err) {
      messageError.value = err instanceof Error ? err.message : '游戏启动失败'
    } finally {
      gameLoading.value = false
    }
  }

  async function submitGameAnswer(answer: string) {
    const conversation = currentConversation.value
    const game = conversation?.game
    if (
      !conversation ||
      !game ||
      game.status !== 'active' ||
      gameLoading.value
    ) {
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
    gameLoading.value = true
    messageError.value = ''

    try {
      const result = await submitGameAnswerRequest(game.id, {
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
      refreshCurrentSummary()
    } catch (err) {
      conversation.messages = conversation.messages.map((message) =>
        message.clientMessageId === clientMessageId
          ? { ...message, status: 'failed' }
          : message,
      )
      messageError.value = err instanceof Error ? err.message : '答案提交失败'
    } finally {
      gameLoading.value = false
    }
  }

  async function requestGameHint() {
    const conversation = currentConversation.value
    const game = conversation?.game
    if (
      !conversation ||
      !game ||
      game.status !== 'active' ||
      gameLoading.value
    ) {
      return
    }

    gameLoading.value = true
    messageError.value = ''
    try {
      const result = await requestGameHintRequest(game.id)
      conversation.game = result.gameSession
      if (result.messages.length) {
        conversation.messages = mergeMessages(conversation.messages, result.messages)
      } else {
        conversation.messages.push(
          createLocalMessage('assistant', result.hintText, 'gameHint'),
        )
      }
      refreshCurrentSummary()
    } catch (err) {
      messageError.value = err instanceof Error ? err.message : '提示获取失败'
    } finally {
      gameLoading.value = false
    }
  }

  async function exitGame() {
    const conversation = currentConversation.value
    const game = conversation?.game
    if (!conversation || !game || gameLoading.value) return

    gameLoading.value = true
    messageError.value = ''
    try {
      const result = await endGame(game.id)
      conversation.messages = mergeMessages(conversation.messages, result.messages)
      conversation.game = null
      refreshCurrentSummary()
    } catch (err) {
      messageError.value = err instanceof Error ? err.message : '退出游戏失败'
    } finally {
      gameLoading.value = false
    }
  }

  function stopSending() {
    // 只有 SSE transport 会真正中断请求；同步 transport 下按钮不会展示。
    activeAbortController?.abort()
  }

  function setDraft(conversationId: string, text: string) {
    drafts.value[conversationId] = text
  }

  function clearDraft(conversationId: string) {
    drafts.value[conversationId] = ''
  }

  function refreshCurrentSummary() {
    const conversation = currentConversation.value
    if (!conversation) return
    conversation.updatedAt = Date.now()
    const summary = summaryFromDetail(conversation)
    // 只有产生新消息时才把会话明确移到顶部，点击会话不会触发这个函数。
    conversations.value = [
      summary,
      ...conversations.value.filter((item) => item.id !== summary.id),
    ]
  }

  return reactive({
    conversations,
    sortedConversations,
    currentId,
    currentConversation,
    loadingConversations,
    loadingConversation,
    loadingOlder,
    error,
    messageError,
    messagesHasMore,
    nextCursor,
    sending,
    canStopStreaming,
    sidebarOpen,
    configOpen,
    configSaving,
    configError,
    titleSaving,
    titleError,
    gameLoading,
    drafts,
    loadConversations,
    highlightConversation,
    loadConversation,
    createConversation,
    removeConversation,
    archiveConversation,
    renameConversation,
    clearCurrent,
    loadOlderMessages,
    updatePersona,
    flushConfig,
    saveAIConfig,
    resetPersona,
    sendMessage,
    stopSending,
    startGame,
    submitGameAnswer,
    requestGameHint,
    exitGame,
    setDraft,
    clearDraft,
  })
}

export type ChatWorkspace = ReturnType<typeof useChatWorkspace>

const CHAT_WORKSPACE_KEY: InjectionKey<ChatWorkspace> = Symbol('chatWorkspace')

export function provideChatWorkspace(): ChatWorkspace {
  const workspace = useChatWorkspace()
  provide(CHAT_WORKSPACE_KEY, workspace)
  return workspace
}

export function useChatWorkspaceContext(): ChatWorkspace {
  const workspace = inject(CHAT_WORKSPACE_KEY)
  if (!workspace) {
    throw new Error('useChatWorkspaceContext must be used inside ChatView')
  }
  return workspace
}
