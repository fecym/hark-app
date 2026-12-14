<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { Send, Square } from '@lucide/vue'
import { useChatWorkspaceContext } from '../composables/useChatWorkspace'
import type { Conversation } from '../types/chat'

const props = defineProps<{
  conversation: Conversation
}>()

const store = useChatWorkspaceContext()
const streaming = computed(() => store.streaming)
const composing = ref(false)
const textareaRef = ref<HTMLTextAreaElement | null>(null)
const maxLength = 4000

const text = computed({
  get: () => store.drafts[props.conversation.id] ?? '',
  set: (value: string) => store.setDraft(props.conversation.id, value),
})

const isCurrentStreaming = computed(
  () => streaming.value?.conversationId === props.conversation.id,
)
const hasOtherStream = computed(
  () => Boolean(streaming.value && !isCurrentStreaming.value),
)
const isGameActive = computed(
  () => props.conversation.game?.status === 'active',
)
const disabled = computed(
  () => hasOtherStream.value || store.gameLoading,
)
const placeholder = computed(() => {
  if (isGameActive.value) return '输入你的答案…'
  if (hasOtherStream.value) return '另一段回复还在生成…'
  return '说点什么…'
})

watch(
  () => text.value,
  async () => {
    await nextTick()
    const element = textareaRef.value
    if (!element) return
    element.style.height = 'auto'
    element.style.height = `${Math.min(element.scrollHeight, 144)}px`
  },
)

function submit() {
  const content = text.value.trim()
  if (!content || streaming.value || disabled.value) return
  void store.sendMessage(content)
}

function handleKeydown(event: KeyboardEvent) {
  if (event.key !== 'Enter' || event.shiftKey || composing.value) return
  event.preventDefault()
  submit()
}
</script>

<template>
  <div class="shrink-0 border-t border-stone-200/80 bg-white/85 px-3 pb-3 pt-2.5 backdrop-blur-xl sm:px-5 sm:pb-4">
    <div class="mx-auto max-w-3xl">
      <div class="flex items-end gap-2 rounded-2xl border border-stone-200 bg-white p-2 shadow-sm shadow-stone-900/[0.03] transition focus-within:border-blue-300 focus-within:ring-4 focus-within:ring-blue-100/60">
        <textarea
          ref="textareaRef"
          v-model="text"
          rows="1"
          :maxlength="maxLength"
          :disabled="disabled"
          class="max-h-36 min-h-9 flex-1 resize-none bg-transparent px-2 py-1.5 text-[14px] leading-6 text-stone-700 outline-none placeholder:text-stone-300 disabled:cursor-not-allowed disabled:opacity-50"
          :placeholder="placeholder"
          @compositionstart="composing = true"
          @compositionend="composing = false"
          @keydown="handleKeydown"
        />

        <button
          v-if="isCurrentStreaming"
          type="button"
          class="grid size-9 shrink-0 place-items-center rounded-xl bg-stone-800 text-white transition hover:bg-stone-700"
          aria-label="停止生成"
          @click="store.stopStreaming"
        >
          <Square :size="14" fill="currentColor" />
        </button>
        <button
          v-else
          type="button"
          :disabled="!text.trim() || disabled"
          class="grid size-9 shrink-0 place-items-center rounded-xl bg-blue-600 text-white transition hover:bg-blue-700 disabled:cursor-not-allowed disabled:bg-stone-200 disabled:text-stone-400"
          aria-label="发送消息"
          @click="submit"
        >
          <Send :size="15" />
        </button>
      </div>

      <div class="flex items-center justify-between px-2 pt-1.5 text-[10px] text-stone-400">
        <span>Enter 发送 · Shift + Enter 换行</span>
        <span>{{ Array.from(text).length }}/{{ maxLength }}</span>
      </div>
    </div>
  </div>
</template>
