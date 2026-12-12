<script setup lang="ts">
import { ArrowRight, Sparkles } from '@lucide/vue'
import { ASSISTANTS } from '../data/assistants'
import type { AssistantKey } from '../types/chat'
import Modal from './Modal.vue'

defineProps<{
  open: boolean
}>()

const emit = defineEmits<{
  close: []
  pick: [key: AssistantKey]
}>()
</script>

<template>
  <Modal
    :open="open"
    title="选个助手"
    description="先选一个此刻最接近你需要的对话方式，之后还能调整语气。"
    @close="emit('close')"
  >
    <div class="space-y-2">
      <button
        v-for="assistant in ASSISTANTS"
        :key="assistant.key"
        type="button"
        class="group flex w-full items-center gap-3 rounded-xl border border-stone-200 bg-white px-3 py-3 text-left transition hover:-translate-y-0.5 hover:border-blue-300 hover:bg-blue-50/60 hover:shadow-sm"
        @click="emit('pick', assistant.key)"
      >
        <span
          class="grid size-10 shrink-0 place-items-center rounded-xl bg-stone-100 text-sm font-semibold text-stone-600 transition group-hover:bg-blue-100 group-hover:text-blue-700"
        >
          {{ assistant.shortName }}
        </span>
        <span class="min-w-0 flex-1">
          <span class="block text-sm font-medium text-stone-800">{{ assistant.name }}</span>
          <span class="mt-0.5 block text-xs text-stone-500">{{ assistant.description }}</span>
        </span>
        <ArrowRight
          :size="16"
          class="text-stone-300 transition group-hover:translate-x-0.5 group-hover:text-blue-500"
        />
      </button>
    </div>
    <p class="mt-4 flex items-center gap-1.5 text-[11px] leading-5 text-stone-400">
      <Sparkles :size="12" />
      助手只决定对话方式，你随时可以在右侧调整语气。
    </p>
  </Modal>
</template>
