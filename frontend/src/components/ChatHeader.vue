<script setup lang="ts">
import { computed } from 'vue'
import { RouterLink } from 'vue-router'
import { Menu, Settings, SlidersHorizontal } from '@lucide/vue'
import { getAssistant } from '../data/assistants'
import type { Conversation } from '../types/chat'

const props = defineProps<{
  conversation: Conversation | null
}>()

const emit = defineEmits<{
  openSidebar: []
  openConfig: []
}>()

const assistant = computed(() =>
  props.conversation ? getAssistant(props.conversation.assistantKey) : null,
)
</script>

<template>
  <header class="flex h-16 shrink-0 items-center gap-3 border-b border-zinc-200/60 bg-[#FFFFFF] px-4 sm:px-5">
    <button
      type="button"
      class="icon-button lg:hidden"
      aria-label="打开会话列表"
      @click="emit('openSidebar')"
    >
      <Menu :size="19" />
    </button>

    <div class="min-w-0 flex-1">
      <div class="flex items-center gap-2">
        <h1 class="min-w-0 truncate text-[15px] font-semibold tracking-tight text-zinc-800">
          {{ conversation?.title ?? 'Hark' }}
        </h1>
        <span
          v-if="assistant"
          class="hidden rounded-full bg-zinc-100 px-2 py-0.5 text-[11px] text-zinc-500 sm:inline"
        >
          {{ assistant.name }}
        </span>
      </div>
      <p class="mt-0.5 text-[11px] text-zinc-500">
        {{ assistant?.description ?? '点左上角选择助手开始' }}
      </p>
    </div>

    <RouterLink
      to="/settings"
      class="icon-button"
      aria-label="打开配置中心"
      title="配置中心"
    >
      <Settings :size="18" />
    </RouterLink>
    <button
      type="button"
      class="icon-button xl:hidden"
      aria-label="打开 AI 配置"
      title="会话 AI 配置"
      @click="emit('openConfig')"
    >
      <SlidersHorizontal :size="18" />
    </button>
  </header>
</template>
