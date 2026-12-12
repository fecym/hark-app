<script setup lang="ts">
import { computed } from 'vue'
import { MessageCircleHeart, Plus, RotateCcw, X } from '@lucide/vue'
import { getAssistant } from '../data/assistants'
import { formatRelativeTime } from '../lib/format'
import { useChatStore } from '../stores/chatStore'
import UserMenu from './UserMenu.vue'

const emit = defineEmits<{
  new: []
  select: [id: string]
  close: []
}>()

const store = useChatStore()
const sortedConversations = computed(() =>
  [...store.conversations].sort((a, b) => b.updatedAt - a.updatedAt),
)

function resetDemoData() {
  if (!window.confirm('恢复为初始演示数据？当前本地对话会被清除。')) return
  store.resetDemoData()
  emit('select', store.currentId ?? '')
}
</script>

<template>
  <div class="flex h-full w-[276px] flex-col border-r border-stone-200/80 bg-white/90 backdrop-blur-xl">
    <header class="flex items-center justify-between border-b border-stone-100 px-4 py-4">
      <div class="flex items-center gap-2.5">
        <span class="grid size-9 place-items-center rounded-xl bg-blue-600 text-white shadow-sm shadow-blue-600/25">
          <MessageCircleHeart :size="19" />
        </span>
        <div>
          <div class="text-[15px] font-semibold tracking-tight text-stone-800">小记</div>
          <div class="text-[10px] tracking-wide text-stone-400">慢一点，也可以</div>
        </div>
      </div>
      <div class="flex items-center gap-1">
        <button
          type="button"
          class="icon-button text-blue-600"
          aria-label="新建会话"
          @click="emit('new')"
        >
          <Plus :size="18" />
        </button>
        <button
          type="button"
          class="icon-button lg:hidden"
          aria-label="关闭会话列表"
          @click="emit('close')"
        >
          <X :size="18" />
        </button>
      </div>
    </header>

    <div class="flex items-center justify-between px-4 pb-2 pt-4">
      <span class="section-label">最近对话</span>
      <span class="text-[10px] text-stone-400">{{ sortedConversations.length }} 个</span>
    </div>

    <nav class="min-h-0 flex-1 overflow-y-auto px-2 pb-3">
      <div
        v-if="sortedConversations.length === 0"
        class="mx-2 mt-3 rounded-xl border border-dashed border-stone-200 px-4 py-6 text-center text-xs leading-6 text-stone-400"
      >
        还没有对话<br />选个助手开始吧
      </div>

      <div v-else class="space-y-1">
        <button
          v-for="conversation in sortedConversations"
          :key="conversation.id"
          type="button"
          :class="[
            'group w-full rounded-xl px-2.5 py-2.5 text-left transition',
            conversation.id === store.currentId
              ? 'bg-blue-50 text-blue-950 shadow-[inset_0_0_0_1px_rgb(191_219_254)]'
              : 'text-stone-700 hover:bg-stone-50',
          ]"
          @click="emit('select', conversation.id)"
        >
          <div class="flex items-start gap-2.5">
            <span
              :class="[
                'mt-0.5 grid size-8 shrink-0 place-items-center rounded-lg text-[11px] font-semibold',
                conversation.id === store.currentId
                  ? 'bg-blue-100 text-blue-700'
                  : 'bg-stone-100 text-stone-500',
              ]"
            >
              {{ getAssistant(conversation.assistantKey).shortName }}
            </span>
            <span class="min-w-0 flex-1">
              <span class="flex items-center gap-1.5">
                <span class="min-w-0 flex-1 truncate text-[13px] font-medium">
                  {{ conversation.title }}
                </span>
                <span
                  v-if="store.streaming?.conversationId === conversation.id"
                  class="size-1.5 shrink-0 animate-pulse rounded-full bg-blue-500"
                />
              </span>
              <span class="mt-0.5 flex items-center justify-between gap-2 text-[10px] text-stone-400">
                <span class="truncate">{{ getAssistant(conversation.assistantKey).name }}</span>
                <span class="shrink-0">{{ formatRelativeTime(conversation.updatedAt) }}</span>
              </span>
            </span>
          </div>
        </button>
      </div>
    </nav>

    <footer class="border-t border-stone-100 p-3">
      <UserMenu class="mb-2" />
      <button
        type="button"
        class="flex w-full items-center gap-2 rounded-lg px-2.5 py-2 text-left text-[11px] text-stone-400 transition hover:bg-stone-50 hover:text-stone-600"
        @click="resetDemoData"
      >
        <RotateCcw :size="13" />
        演示数据保存在本机，点此重置
      </button>
    </footer>
  </div>
</template>
