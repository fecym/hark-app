<script setup lang="ts">
import { Gamepad2, Lightbulb, LoaderCircle, LogOut } from '@lucide/vue'
import { GAME_DEFINITIONS } from '../data/games'
import type { GameSession } from '../types/chat'

const props = defineProps<{
  game: GameSession
  loading?: boolean
}>()

const emit = defineEmits<{
  hint: []
  exit: []
}>()
</script>

<template>
  <div class="flex h-10 shrink-0 items-center gap-2 border-b border-amber-200/70 bg-amber-50 px-4 text-xs text-amber-800 sm:px-5">
    <Gamepad2 :size="14" />
    <span class="font-medium">游戏中 · {{ GAME_DEFINITIONS[props.game.gameType].name }}</span>
    <span class="text-amber-600">
      第 {{ game.currentRoundNo }}/{{ game.totalRounds }} 题
    </span>
    <span class="text-amber-600">答对 {{ game.correctCount }} 题</span>
    <span class="text-amber-600">得分 {{ game.score }}</span>
    <span class="text-amber-600">连对 {{ game.streak }} 个</span>
    <div class="ml-auto flex items-center gap-1">
      <button
        type="button"
        class="flex items-center gap-1 rounded-md px-2 py-1 text-[11px] text-amber-700 transition hover:bg-amber-100 disabled:opacity-50"
        :disabled="loading"
        @click="emit('hint')"
      >
        <LoaderCircle v-if="loading" :size="12" class="animate-spin" />
        <Lightbulb v-else :size="12" />
        提示
      </button>
      <button
        type="button"
        class="flex items-center gap-1 rounded-md px-2 py-1 text-[11px] text-stone-500 transition hover:bg-amber-100 hover:text-stone-700 disabled:opacity-50"
        :disabled="loading"
        @click="emit('exit')"
      >
        <LogOut :size="12" />
        退出游戏
      </button>
    </div>
  </div>
</template>
