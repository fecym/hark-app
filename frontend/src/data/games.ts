import type { GameType } from '../types/chat'

export interface GameQuestion {
  prompt: string
  answerText: string
  keywords: string[]
  hint: string
}

export interface GameDefinition {
  name: string
  description: string
  questions: GameQuestion[]
}

export const GAME_DEFINITIONS: Record<GameType, GameDefinition> = {
  riddle: {
    name: '猜谜',
    description: '猜一个生活里的小东西',
    questions: [
      {
        prompt: '来个谜语：什么东西越洗越脏？',
        answerText: '水',
        keywords: ['水'],
        hint: '你每天都在用',
      },
      {
        prompt: '再来一个：什么东西有脚却不会走路？',
        answerText: '桌子',
        keywords: ['桌子', '桌'],
        hint: '吃饭的时候会用到',
      },
    ],
  },
  idiom: {
    name: '歇后语',
    description: '接上一句熟悉的老话',
    questions: [
      {
        prompt: '歇后语：泥菩萨过江——？',
        answerText: '自身难保',
        keywords: ['自身难保'],
        hint: '自己都顾不过来',
      },
    ],
  },
  poemNext: {
    name: '接下句',
    description: '把缺掉的诗句补上',
    questions: [
      {
        prompt: '接下一句：床前明月光，____',
        answerText: '疑是地上霜',
        keywords: ['疑是地上霜'],
        hint: '它看起来像地上的霜',
      },
      {
        prompt: '接下一句：海内存知己，____',
        answerText: '天涯若比邻',
        keywords: ['天涯若比邻'],
        hint: '再远也像邻居',
      },
    ],
  },
  poemChain: {
    name: '飞花令',
    description: '说一句带指定字的诗',
    questions: [
      {
        prompt: '飞花令，字是「月」。说一句含这个字的诗，不许重复。',
        answerText: '带“月”的诗句',
        keywords: ['月'],
        hint: '比如“举头望明月”',
      },
    ],
  },
  brain: {
    name: '急转弯',
    description: '换个角度想问题',
    questions: [
      {
        prompt: '脑筋急转弯：什么东西越拿越多？',
        answerText: '拿东西的次数',
        keywords: ['拿', '次数'],
        hint: '和“拿”这个动作有关',
      },
    ],
  },
}

export function getGameQuestion(type: GameType, index: number): GameQuestion {
  const questions = GAME_DEFINITIONS[type].questions
  return questions[index % questions.length]
}

export function judgeGameAnswer(type: GameType, questionIndex: number, answer: string): boolean {
  const question = getGameQuestion(type, questionIndex)
  const normalized = answer.replace(/[\s，。！？、,.!?]/g, '').toLowerCase()
  return question.keywords.some((keyword) => normalized.includes(keyword.toLowerCase()))
}
