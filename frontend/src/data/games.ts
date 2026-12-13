import type { GameType } from '../types/chat'

export interface GameDefinition {
  name: string
  description: string
}

export const GAME_DEFINITIONS: Record<GameType, GameDefinition> = {
  riddle: {
    name: '猜谜',
    description: '猜一个生活里的小东西',
  },
  idiom: {
    name: '歇后语',
    description: '接上一句熟悉的老话',
  },
  poemNext: {
    name: '接下句',
    description: '把缺掉的诗句补上',
  },
  poemChain: {
    name: '飞花令',
    description: '说一句带指定字的诗',
  },
  brain: {
    name: '急转弯',
    description: '换个角度想问题',
  },
}
