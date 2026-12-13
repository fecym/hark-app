import { ApiError, apiFetch } from './http'
import { normalizeMessage } from './messages'
import type {
  GameAnswerResult,
  GameEndResult,
  GameHintResult,
  GameRound,
  GameSession,
  GameStartResult,
  GameType,
} from '../types/chat'

interface GameSessionResponse {
  id: string
  gameType: GameType
  status: GameSession['status']
  score: number
  correctCount?: number
  totalRounds?: number
  streak: number
  maxStreak?: number
  currentRoundNo?: number
  startedAt: string | number
  endedAt?: string | number | null
}

interface GameRoundResponse {
  id: string
  roundNo: number
  promptText: string
  status?: GameRound['status']
  hintText?: string | null
}

interface GameResponse {
  gameSession: GameSessionResponse
  currentRound?: GameRoundResponse | null
  nextRound?: GameRoundResponse | null
  hintText?: string
  isCorrect?: boolean
  correctAnswer?: string | null
  messages?: unknown[]
}

function toTimestamp(value: string | number | null | undefined): number | null {
  if (value === null || value === undefined) return null
  if (typeof value === 'number') return value
  const parsed = Date.parse(value)
  return Number.isNaN(parsed) ? null : parsed
}

function normalizeRound(item: GameRoundResponse | null | undefined): GameRound | null {
  if (!item) return null
  return {
    id: item.id,
    roundNo: item.roundNo,
    promptText: item.promptText,
    status: item.status ?? 'asking',
    hintText: item.hintText ?? null,
  }
}

function normalizeGame(item: GameSessionResponse, round?: GameRoundResponse | null): GameSession {
  return {
    id: item.id,
    gameType: item.gameType,
    status: item.status,
    score: item.score,
    correctCount: item.correctCount ?? 0,
    totalRounds: item.totalRounds ?? 0,
    streak: item.streak,
    maxStreak: item.maxStreak ?? 0,
    currentRoundNo: item.currentRoundNo ?? round?.roundNo ?? 0,
    startedAt: toTimestamp(item.startedAt) ?? Date.now(),
    endedAt: toTimestamp(item.endedAt),
    currentRound: normalizeRound(round),
  }
}

function normalizeMessages(items: unknown[] | undefined) {
  if (!items) return []
  return items.map((item) => normalizeMessage(item as Parameters<typeof normalizeMessage>[0]))
}

export const gamesApi = {
  async getActive(conversationId: string): Promise<GameSession | null> {
    try {
      const data = await apiFetch<GameResponse | null>(
        `/conversations/${conversationId}/active-game`,
      )
      if (!data?.gameSession) return null
      return normalizeGame(data.gameSession, data.currentRound)
    } catch (error) {
      if (error instanceof ApiError && error.status === 404) return null
      throw error
    }
  },

  async start(conversationId: string, gameType: GameType): Promise<GameStartResult> {
    const data = await apiFetch<GameResponse>(
      `/conversations/${conversationId}/games`,
      {
        method: 'POST',
        body: JSON.stringify({ gameType }),
      },
    )
    return {
      gameSession: normalizeGame(data.gameSession, data.currentRound),
      currentRound: normalizeRound(data.currentRound)!,
      messages: normalizeMessages(data.messages),
    }
  },

  async answer(
    gameSessionId: string,
    payload: { clientMessageId: string; answer: string },
  ): Promise<GameAnswerResult> {
    const data = await apiFetch<GameResponse>(
      `/game-sessions/${gameSessionId}/answers`,
      {
        method: 'POST',
        body: JSON.stringify(payload),
      },
    )
    return {
      isCorrect: Boolean(data.isCorrect),
      correctAnswer: data.correctAnswer ?? null,
      gameSession: normalizeGame(data.gameSession, data.nextRound),
      nextRound: normalizeRound(data.nextRound),
      messages: normalizeMessages(data.messages),
    }
  },

  async hint(gameSessionId: string): Promise<GameHintResult> {
    const data = await apiFetch<GameResponse>(
      `/game-sessions/${gameSessionId}/hint`,
      { method: 'POST' },
    )
    return {
      hintText: data.hintText ?? '暂时没有更多提示',
      gameSession: normalizeGame(data.gameSession, data.currentRound),
      messages: normalizeMessages(data.messages),
    }
  },

  async end(gameSessionId: string): Promise<GameEndResult> {
    const data = await apiFetch<GameResponse>(
      `/game-sessions/${gameSessionId}/end`,
      { method: 'POST' },
    )
    return {
      gameSession: normalizeGame(data.gameSession, data.currentRound),
      messages: normalizeMessages(data.messages),
    }
  },
}
