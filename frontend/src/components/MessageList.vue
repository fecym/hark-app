<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { Check, Copy, LoaderCircle, Sparkles } from '@lucide/vue'
import { getAssistant } from '../data/assistants'
import { formatTime } from '../lib/format'
import type { ChatMessage, Conversation } from '../types/chat'

const props = defineProps<{
  conversation: Conversation
  hasMore: boolean
  loadingOlder: boolean
}>()

const emit = defineEmits<{
  loadOlder: []
}>()

const listRef = ref<HTMLDivElement | null>(null)
const atBottom = ref(true)
const copiedId = ref<string | null>(null)
const assistant = computed(() => getAssistant(props.conversation.assistantKey))

const kinds: Partial<Record<ChatMessage['kind'], string>> = {
  gameQuestion: '题目',
  gameAnswer: '回答',
  gameHint: '提示',
  gameResult: '结果',
  gameSummary: '战绩',
}

function isGameMessage(message: ChatMessage): boolean {
  return message.kind.startsWith('game')
}

async function scrollToBottom(force = false) {
  if (!force && !atBottom.value) return
  await nextTick()
  const element = listRef.value
  if (element) element.scrollTop = element.scrollHeight
}

function handleScroll(event: Event) {
  const element = event.currentTarget as HTMLDivElement
  const distance = element.scrollHeight - element.scrollTop - element.clientHeight
  atBottom.value = distance < 80
}

async function copyMessage(message: ChatMessage) {
  await navigator.clipboard.writeText(message.content)
  copiedId.value = message.id
  window.setTimeout(() => {
    copiedId.value = null
  }, 1200)
}

watch(
  () => props.conversation.id,
  () => {
    atBottom.value = true
    void scrollToBottom(true)
  },
)

// 不只监听消息数量：SSE 增量是修改最后一条消息的 content，
// 数量不变，所以还要监听它的文本长度和状态，才能跟随流式输出滚动到底部。
watch(
  () => {
    const last = props.conversation.messages.at(-1)
    return `${last?.id ?? ''}:${last?.content.length ?? 0}:${last?.status ?? ''}`
  },
  () => {
    void scrollToBottom()
  },
)

onMounted(() => {
  void scrollToBottom(true)
})
</script>

<template>
  <div ref="listRef" class="chat-scroll flex-1 overflow-y-auto px-4 py-5 sm:px-6" @scroll="handleScroll">
    <div class="mx-auto flex w-full max-w-3xl flex-col gap-5">
      <button
        v-if="hasMore"
        type="button"
        class="mx-auto flex items-center gap-1.5 rounded-full border border-stone-200 bg-white px-3 py-1.5 text-[10px] text-stone-500 shadow-sm transition hover:border-blue-200 hover:text-blue-600"
        :disabled="loadingOlder"
        @click="emit('loadOlder')"
      >
        <LoaderCircle v-if="loadingOlder" :size="12" class="animate-spin" />
        加载更早消息
      </button>

      <div class="flex items-center justify-center gap-2 py-1 text-[10px] text-stone-400">
        <span class="h-px w-12 bg-stone-200" />
        对话记录
        <span class="h-px w-12 bg-stone-200" />
      </div>

      <div
        v-if="conversation.messages.length === 0"
        class="mt-24 flex flex-col items-center text-center text-stone-400"
      >
        <span class="grid size-12 place-items-center rounded-2xl bg-blue-50 text-blue-500">
          <Sparkles :size="21" />
        </span>
        <p class="mt-4 text-sm font-medium text-stone-600">从一句很小的话开始</p>
        <p class="mt-1 text-xs">不用组织好语言，想到什么就说什么。</p>
      </div>

      <article
        v-for="message in conversation.messages"
        :key="message.id"
        :class="[
          'group flex items-end gap-2.5',
          message.role === 'user' ? 'flex-row-reverse' : '',
        ]"
      >
        <span
          v-if="message.role === 'assistant'"
          class="grid size-8 shrink-0 place-items-center rounded-xl bg-stone-100 text-[11px] font-semibold text-stone-500"
        >
          {{ assistant.shortName }}
        </span>

        <div
          :class="[
            'flex max-w-[82%] flex-col',
            message.role === 'user' ? 'items-end' : 'items-start',
          ]"
        >
          <span
            v-if="kinds[message.kind]"
            :class="[
              'mb-1 rounded-full px-2 py-0.5 text-[9px] font-medium',
              message.role === 'user'
                ? 'bg-blue-100 text-blue-600'
                : 'bg-amber-50 text-amber-700',
            ]"
          >
            {{ kinds[message.kind] }}
          </span>

          <div
            :class="[
              'relative whitespace-pre-wrap break-words rounded-2xl px-4 py-2.5 text-[14px] leading-7 shadow-sm',
              message.role === 'user'
                ? 'rounded-br-md bg-blue-600 text-white shadow-blue-600/10'
                : isGameMessage(message)
                  ? 'rounded-bl-md border border-amber-200 bg-amber-50 text-stone-700 shadow-amber-900/[0.03]'
                  : 'rounded-bl-md border border-stone-200/80 bg-white text-stone-700 shadow-stone-900/[0.03]',
              message.status === 'failed' ? 'border-red-200 bg-red-50 text-red-700' : '',
            ]"
          >
            {{ message.content
            }}<span
              v-if="message.status === 'streaming'"
              class="ml-0.5 inline-block h-[1em] w-1 translate-y-[2px] animate-pulse rounded-full bg-blue-400"
            />
            <span v-if="message.status === 'pending'" class="ml-2 text-[10px] opacity-60">
              发送中…
            </span>
            <span v-if="message.status === 'cancelled'" class="ml-2 text-[10px] opacity-60">
              已停止
            </span>
            <span v-if="message.status === 'failed'" class="ml-2 text-[10px] opacity-70">
              发送失败
            </span>
          </div>

          <div
            :class="[
              'mt-1 flex items-center gap-2 px-1 text-[10px] text-stone-400',
              message.role === 'user' ? 'flex-row-reverse' : '',
            ]"
          >
            <span>{{ formatTime(message.createdAt) }}</span>
            <button
              v-if="
                message.role === 'assistant' &&
                message.content &&
                message.status !== 'streaming'
              "
              type="button"
              class="flex items-center gap-1 opacity-0 transition hover:text-stone-600 group-hover:opacity-100"
              @click="copyMessage(message)"
            >
              <Check v-if="copiedId === message.id" :size="11" />
              <Copy v-else :size="11" />
              {{ copiedId === message.id ? '已复制' : '复制' }}
            </button>
          </div>
        </div>
      </article>

      <div class="h-1" />
    </div>
  </div>
</template>
