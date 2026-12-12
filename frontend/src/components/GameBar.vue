<script setup lang="ts">
import { Gamepad2, LogOut } from '@lucide/vue'
import type { GameSession } from '../types/chat'

defineProps<{
  game: GameSession
}>()

const emit = defineEmits<{
  exit: []
}>()
</script>

<template>
  <div class="flex h-10 shrink-0 items-center gap-2 border-b border-amber-200/70 bg-amber-50 px-4 text-xs text-amber-800 sm:px-5">
    <Gamepad2 :size="14" />
    <span class="font-medium">游戏中 · {{ game.name }}</span>
    <span class="text-amber-600">连对 {{ game.streak }} 个</span>
    <button
      type="button"
      class="ml-auto flex items-center gap-1 rounded-md px-2 py-1 text-[11px] text-stone-500 transition hover:bg-amber-100 hover:text-stone-700"
      @click="emit('exit')"
    >
      <LogOut :size="12" />
      退出游戏
    </button>
  </div>
</template>
