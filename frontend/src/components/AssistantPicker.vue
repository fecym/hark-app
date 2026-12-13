<script setup lang="ts">
import { computed, watch } from 'vue'
import { ArrowRight, LoaderCircle, RefreshCcw, Sparkles } from '@lucide/vue'
import { useCatalog } from '../composables/useCatalog'
import type { AssistantKey } from '../types/chat'
import Modal from './Modal.vue'

const props = defineProps<{
  open: boolean
  creating?: boolean
  error?: string
}>()

const emit = defineEmits<{
  close: []
  pick: [key: AssistantKey]
}>()

const catalog = useCatalog()
const assistants = computed(() => catalog.assistants)

watch(
  () => props.open,
  (open) => {
    if (open) void catalog.loadAssistants()
  },
  { immediate: true },
)
</script>

<template>
  <Modal
    :open="open"
    title="选个助手"
    description="先选一个此刻最接近你需要的对话方式，之后还能调整语气。"
    @close="emit('close')"
  >
    <div v-if="error" class="mb-3 rounded-xl bg-red-50 px-3 py-2.5 text-[11px] text-red-600">
      {{ error }}
    </div>

    <div v-if="catalog.assistantsError" class="mb-3 rounded-xl bg-red-50 px-3 py-2.5 text-[11px] text-red-600">
      <div class="flex items-start justify-between gap-3">
        <span>{{ catalog.assistantsError }}</span>
        <button
          type="button"
          class="flex shrink-0 items-center gap-1 font-medium hover:text-red-700"
          @click="catalog.loadAssistants(true)"
        >
          <RefreshCcw :size="11" />
          重试
        </button>
      </div>
      <p class="mt-1 text-red-400">当前展示的是本地备用预设。</p>
    </div>

    <div class="relative space-y-2">
      <div
        v-if="catalog.assistantsLoading"
        class="absolute inset-0 z-10 grid place-items-center rounded-xl bg-white/60 backdrop-blur-[1px]"
      >
        <LoaderCircle :size="20" class="animate-spin text-blue-500" />
      </div>

      <button
        v-for="assistant in assistants"
        :key="assistant.key"
        type="button"
        class="group flex w-full items-center gap-3 rounded-xl border border-stone-200 bg-white px-3 py-3 text-left transition hover:-translate-y-0.5 hover:border-blue-300 hover:bg-blue-50/60 hover:shadow-sm disabled:cursor-wait disabled:opacity-60"
        :disabled="creating"
        @click="emit('pick', assistant.key)"
      >
        <span class="grid size-10 shrink-0 place-items-center rounded-xl bg-stone-100 text-sm font-semibold text-stone-600 transition group-hover:bg-blue-100 group-hover:text-blue-700">
          {{ assistant.shortName }}
        </span>
        <span class="min-w-0 flex-1">
          <span class="block text-sm font-medium text-stone-800">{{ assistant.name }}</span>
          <span class="mt-0.5 block text-xs text-stone-500">{{ assistant.description }}</span>
        </span>
        <ArrowRight :size="16" class="text-stone-300 transition group-hover:translate-x-0.5 group-hover:text-blue-500" />
      </button>
    </div>

    <p class="mt-4 flex items-center gap-1.5 text-[11px] leading-5 text-stone-400">
      <Sparkles :size="12" />
      助手只决定对话方式，你随时可以在右侧调整语气。
    </p>
  </Modal>
</template>
