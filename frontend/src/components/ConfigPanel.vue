<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { Gamepad2, LoaderCircle, Pencil, Plus, RotateCcw, Sparkles, Trash2, X } from '@lucide/vue'
import { GAME_DEFINITIONS } from '../data/games'
import { useCatalog } from '../composables/useCatalog'
import { useChatWorkspaceContext } from '../composables/useChatWorkspace'
import type { Conversation, GameType, ToneTemplate } from '../types/chat'
import ToneEditor from './ToneEditor.vue'

const props = defineProps<{
  conversation: Conversation
}>()

const emit = defineEmits<{
  close: []
}>()

const store = useChatWorkspaceContext()
const catalog = useCatalog()
const toneEditorOpen = ref(false)
const editingTone = ref<ToneTemplate | null>(null)
const deleteError = ref('')

onMounted(() => {
  void catalog.loadTones()
})

const GAME_ENTRIES = Object.entries(GAME_DEFINITIONS) as Array<
  [GameType, (typeof GAME_DEFINITIONS)[GameType]]
>

function openNewTone() {
  editingTone.value = null
  toneEditorOpen.value = true
}

function openEditTone(tone: ToneTemplate) {
  editingTone.value = tone
  toneEditorOpen.value = true
}

async function deleteTone(tone: ToneTemplate) {
  if (!window.confirm(`删除模板「${tone.name}」？`)) return
  deleteError.value = ''
  try {
    await catalog.deleteTone(tone.id)
    if (props.conversation.aiConfig.toneKey === tone.key) {
      store.updatePersona({ toneKey: null, toneTemplateId: null })
    }
  } catch (error) {
    deleteError.value = error instanceof Error ? error.message : '删除失败'
  }
}

function applyTone(tone: ToneTemplate) {
  store.updatePersona({
    toneKey: tone.key,
    toneTemplateId: tone.id,
    toneText: tone.description,
  })
}

function onAiNameInput(event: Event) {
  store.updatePersona({ aiName: (event.target as HTMLInputElement).value })
}

function onUserNameInput(event: Event) {
  store.updatePersona({ userName: (event.target as HTMLInputElement).value })
}

function onToneTextInput(event: Event) {
  store.updatePersona({
    toneText: (event.target as HTMLTextAreaElement).value,
    toneKey: null,
    toneTemplateId: null,
  })
}

function onMaxReplyInput(event: Event) {
  const value = Number((event.target as HTMLInputElement).value)
  if (!Number.isFinite(value)) return
  store.updatePersona({
    maxReplyLen: Math.max(10, Math.min(500, Math.round(value))),
  })
}
</script>

<template>
  <aside class="flex h-full w-[320px] flex-col border-l border-stone-200/80 bg-white/90 backdrop-blur-xl">
    <header class="flex h-16 shrink-0 items-center border-b border-stone-100 px-4">
      <div class="flex-1">
        <h2 class="text-sm font-semibold text-stone-800">AI 配置</h2>
        <p class="mt-0.5 flex items-center gap-1 text-[10px] text-stone-400">
          <LoaderCircle v-if="store.configSaving" :size="10" class="animate-spin" />
          {{ store.configSaving ? '正在保存…' : '改动只影响当前会话，自动保存' }}
        </p>
      </div>
      <button
        type="button"
        class="icon-button xl:hidden"
        aria-label="关闭配置"
        @click="emit('close')"
      >
        <X :size="18" />
      </button>
    </header>

    <div class="min-h-0 flex-1 overflow-y-auto px-4 py-5">
      <p v-if="store.configError" class="mb-3 rounded-lg bg-red-50 px-2.5 py-2 text-[10px] leading-5 text-red-600">
        {{ store.configError }}
      </p>

      <section class="space-y-3">
        <div class="flex items-center justify-between">
          <span class="field-label !mb-0">会话人格</span>
          <button
            type="button"
            class="flex items-center gap-1 text-[10px] text-stone-400 transition hover:text-blue-600"
            :disabled="store.configSaving"
            @click="store.resetPersona"
          >
            <RotateCcw :size="11" />
            恢复助手默认
          </button>
        </div>
        <label class="field-label">
          AI 自称
          <input
            class="field-input"
            :value="conversation.aiConfig.aiName"
            maxlength="20"
            @input="onAiNameInput"
          />
        </label>
        <label class="field-label">
          怎么称呼你
          <input
            class="field-input"
            :value="conversation.aiConfig.userName"
            maxlength="20"
            @input="onUserNameInput"
          />
        </label>
      </section>

      <div class="my-5 h-px bg-stone-100" />

      <section>
        <div class="mb-2 flex items-center justify-between">
          <span class="field-label !mb-0">语气风格</span>
          <span class="flex items-center gap-1 text-[10px] text-stone-400">
            <Sparkles :size="11" />
            {{ catalog.tonesLoading ? '同步中…' : '账号同步' }}
          </span>
        </div>

        <p class="mt-3 text-[10px] font-medium uppercase tracking-wider text-stone-400">内置</p>
        <div class="mt-2 flex flex-wrap gap-1.5">
          <button
            v-for="tone in catalog.builtinTones"
            :key="tone.key"
            type="button"
            :class="[
              'tone-chip',
              conversation.aiConfig.toneKey === tone.key ? 'tone-chip-active' : '',
            ]"
            @click="applyTone(tone)"
          >
            {{ tone.name }}
          </button>
        </div>

        <div class="mt-4 flex items-center justify-between">
          <p class="text-[10px] font-medium uppercase tracking-wider text-stone-400">
            我的模板
          </p>
          <button
            type="button"
            class="flex items-center gap-1 text-[11px] text-blue-600 hover:text-blue-700"
            @click="openNewTone"
          >
            <Plus :size="12" />
            新建
          </button>
        </div>

        <p v-if="catalog.tonesError" class="mt-2 rounded-lg bg-amber-50 px-2.5 py-2 text-[10px] leading-5 text-amber-700">
          {{ catalog.tonesError }}
        </p>
        <p v-if="deleteError" class="mt-2 rounded-lg bg-red-50 px-2.5 py-2 text-[10px] text-red-600">
          {{ deleteError }}
        </p>

        <div class="mt-2 flex flex-wrap gap-1.5">
          <p v-if="catalog.customTones.length === 0" class="py-1 text-[11px] text-stone-400">
            还没保存过自己的语气
          </p>
          <div
            v-for="tone in catalog.customTones"
            :key="tone.key"
            :class="[
              'group flex items-center rounded-full border transition',
              conversation.aiConfig.toneKey === tone.key
                ? 'border-blue-200 bg-blue-50 text-blue-700'
                : 'border-stone-200 bg-stone-50 text-stone-600 hover:border-stone-300',
            ]"
          >
            <button
              type="button"
              class="py-1.5 pl-3 pr-1 text-xs"
              @click="applyTone(tone)"
            >
              {{ tone.name }}
            </button>
            <button
              type="button"
              class="p-1 text-stone-300 hover:text-blue-600"
              :aria-label="`编辑 ${tone.name}`"
              @click="openEditTone(tone)"
            >
              <Pencil :size="10" />
            </button>
            <button
              type="button"
              class="py-1 pl-1 pr-2.5 text-stone-300 hover:text-red-500"
              :aria-label="`删除 ${tone.name}`"
              @click="deleteTone(tone)"
            >
              <Trash2 :size="10" />
            </button>
          </div>
        </div>

        <label class="field-label mt-4">
          自由描述
          <textarea
            class="field-textarea min-h-24"
            :value="conversation.aiConfig.toneText"
            maxlength="1000"
            placeholder="也可以直接描述你想要的说话方式…"
            @input="onToneTextInput"
          />
          <span class="mt-1 block text-right text-[10px] font-normal text-stone-400">
            {{ Array.from(conversation.aiConfig.toneText).length }}/1000
          </span>
        </label>
      </section>

      <div class="my-5 h-px bg-stone-100" />

      <label class="field-label">
        回复字数上限
        <div class="relative">
          <input
            type="number"
            class="field-input pr-10"
            min="10"
            max="500"
            :value="conversation.aiConfig.maxReplyLen"
            @input="onMaxReplyInput"
          />
          <span class="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 text-[10px] text-stone-400">
            字
          </span>
        </div>
      </label>

      <div class="my-5 h-px bg-stone-100" />

      <p v-if="store.messageError" class="mb-3 rounded-lg bg-red-50 px-2.5 py-2 text-[10px] leading-5 text-red-600">
        {{ store.messageError }}
      </p>

      <section>
        <div class="flex items-center gap-1.5 text-[11px] font-medium text-stone-600">
          <Gamepad2 :size="14" class="text-amber-600" />
          快捷游戏
        </div>
        <p class="mt-1 text-[10px] leading-5 text-stone-400">
          游戏状态、题目和得分以服务端为准，同一会话同时只能进行一局。
        </p>
        <div class="mt-2 grid grid-cols-2 gap-1.5">
          <button
            v-for="[type, game] in GAME_ENTRIES"
            :key="type"
            type="button"
            :disabled="conversation.game?.status === 'active' || store.gameLoading"
            class="rounded-lg border border-stone-200 bg-white px-2.5 py-2 text-left transition hover:border-amber-200 hover:bg-amber-50 disabled:cursor-not-allowed disabled:opacity-40"
            @click="store.startGame(type)"
          >
            <span class="block text-[11px] font-medium text-stone-700">{{ game.name }}</span>
            <span class="mt-0.5 block truncate text-[9px] text-stone-400">
              {{ game.description }}
            </span>
          </button>
        </div>
      </section>
    </div>
  </aside>

  <ToneEditor
    :open="toneEditorOpen"
    :tone="editingTone"
    @close="toneEditorOpen = false"
  />
</template>
