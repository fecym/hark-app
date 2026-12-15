<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import {
  ChevronDown,
  Gamepad2,
  LoaderCircle,
  Pencil,
  Plus,
  RotateCcw,
  Trash2,
  X,
} from '@lucide/vue'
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

// 只有当前选中的是“我的模板”时，才显示编辑和删除入口。
const selectedCustomTone = computed(() => {
  const toneKey = props.conversation.aiConfig.toneKey
  if (!toneKey) return null
  return catalog.customTones.find((tone) => tone.key === toneKey) ?? null
})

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
      // 删除当前正在使用的模板时，退回“自定义描述”，保留已填写的文本。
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

function onToneSelectChange(event: Event) {
  const toneKey = (event.target as HTMLSelectElement).value
  if (!toneKey) {
    // 选择“自定义描述”时，只解除模板关联，不清空已经写好的语气文本。
    store.updatePersona({ toneKey: null, toneTemplateId: null })
    return
  }

  const tone = catalog.allTones.find((item) => item.key === toneKey)
  if (tone) applyTone(tone)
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
  <aside class="flex h-full w-[320px] flex-col border-l border-zinc-200/60 bg-[#FAFAFA]">
    <header class="flex h-16 shrink-0 items-center border-b border-zinc-200/60 px-4">
      <div class="min-w-0 flex-1">
        <h2 class="text-[14px] font-semibold text-zinc-800">AI 配置</h2>
        <p class="mt-0.5 flex items-center gap-1 text-xs text-zinc-500">
          <LoaderCircle v-if="store.configSaving" :size="10" class="animate-spin" />
          {{ store.configSaving ? '正在保存…' : '仅影响当前会话 · 自动保存' }}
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

    <div class="min-h-0 flex-1 overflow-y-auto px-4 py-4">
      <p
        v-if="store.configError"
        class="mb-3 rounded-lg bg-red-50 px-3 py-2 text-xs leading-5 text-red-600"
      >
        {{ store.configError }}
      </p>

      <!-- 会话人格：两个字段并排，减少纵向堆叠 -->
      <section>
        <div class="flex items-center justify-between gap-2">
          <h3 class="text-[14px] font-semibold text-zinc-800">会话人格</h3>
          <button
            type="button"
            class="flex shrink-0 items-center gap-1 rounded-md px-1.5 py-1 text-xs text-zinc-500 transition hover:bg-white/70 hover:text-brand-600 disabled:opacity-50"
            title="恢复当前会话的助手默认配置"
            :disabled="store.configSaving"
            @click="store.resetPersona"
          >
            <RotateCcw :size="11" />
            恢复默认
          </button>
        </div>
        <p class="mt-0.5 text-xs text-zinc-500">AI 的自称和对你的称呼</p>

        <div class="mt-3 grid grid-cols-2 gap-2.5">
          <label class="field-label">
            AI 自称
            <input
              class="field-input field-input-compact"
              :value="conversation.aiConfig.aiName"
              maxlength="20"
              @input="onAiNameInput"
            />
          </label>
          <label class="field-label">
            怎么称呼你
            <input
              class="field-input field-input-compact"
              :value="conversation.aiConfig.userName"
              maxlength="20"
              @input="onUserNameInput"
            />
          </label>
        </div>
      </section>

      <div class="my-4 h-px bg-zinc-200/80" />

      <!-- 说话语气：下拉选择模板，视觉重点留给语气描述 -->
      <section>
        <div class="flex items-start justify-between gap-2">
          <div class="min-w-0">
            <h3 class="text-[14px] font-semibold text-zinc-800">说话语气</h3>
            <p class="mt-0.5 text-xs text-zinc-500">选择一个模板，也可以在下方直接写</p>
          </div>
          <span class="shrink-0 text-[11px] text-zinc-400">
            {{ catalog.tonesLoading ? '同步中…' : '已同步' }}
          </span>
        </div>

        <label class="field-label mt-3">
          语气模板
          <span class="relative block">
            <select
              class="field-select"
              :value="conversation.aiConfig.toneKey ?? ''"
              @change="onToneSelectChange"
            >
              <option value="">自定义描述</option>
              <optgroup v-if="catalog.builtinTones.length" label="内置语气">
                <option
                  v-for="tone in catalog.builtinTones"
                  :key="tone.key"
                  :value="tone.key"
                >
                  {{ tone.name }}
                </option>
              </optgroup>
              <optgroup v-if="catalog.customTones.length" label="我的模板">
                <option
                  v-for="tone in catalog.customTones"
                  :key="tone.key"
                  :value="tone.key"
                >
                  {{ tone.name }}
                </option>
              </optgroup>
            </select>
            <ChevronDown
              :size="14"
              class="pointer-events-none absolute right-2.5 top-1/2 -translate-y-1/2 text-zinc-400"
            />
          </span>
        </label>

        <div class="mt-2 flex min-h-6 items-center justify-between gap-2">
          <button
            type="button"
            class="flex items-center gap-1 rounded-md px-1.5 py-1 text-xs font-medium text-brand-600 transition hover:bg-white/70 hover:text-brand-700"
            @click="openNewTone"
          >
            <Plus :size="12" />
            新建模板
          </button>

          <div v-if="selectedCustomTone" class="flex items-center gap-1">
            <button
              type="button"
              class="flex items-center gap-1 rounded-md px-1.5 py-1 text-xs text-zinc-500 transition hover:bg-white/70 hover:text-brand-600"
              @click="openEditTone(selectedCustomTone)"
            >
              <Pencil :size="11" />
              编辑
            </button>
            <button
              type="button"
              class="flex items-center gap-1 rounded-md px-1.5 py-1 text-xs text-zinc-500 transition hover:bg-red-50 hover:text-red-500"
              @click="deleteTone(selectedCustomTone)"
            >
              <Trash2 :size="11" />
              删除
            </button>
          </div>
        </div>

        <p
          v-if="catalog.tonesError"
          class="mt-2 rounded-lg bg-amber-50 px-3 py-2 text-xs leading-5 text-amber-700"
        >
          {{ catalog.tonesError }}
        </p>
        <p
          v-if="deleteError"
          class="mt-2 rounded-lg bg-red-50 px-3 py-2 text-xs text-red-600"
        >
          {{ deleteError }}
        </p>

        <label class="field-label mt-3 !text-zinc-700">
          语气描述
          <textarea
            class="field-textarea field-textarea-compact"
            :value="conversation.aiConfig.toneText"
            maxlength="1000"
            placeholder="可以直接描述你想要的说话方式…"
            @input="onToneTextInput"
          />
          <span class="mt-1 block text-right text-[11px] font-normal text-zinc-400">
            {{ Array.from(conversation.aiConfig.toneText).length }}/1000
          </span>
        </label>
      </section>

      <div class="my-4 h-px bg-zinc-200/80" />

      <!-- 回复长度 -->
      <section class="flex items-center justify-between gap-3">
        <div class="min-w-0">
          <h3 class="text-[13px] font-semibold text-zinc-800">回复长度上限</h3>
          <p class="mt-0.5 text-xs text-zinc-500">控制 AI 每次回复的大致字数</p>
        </div>
        <div class="flex shrink-0 items-center gap-1">
          <input
            type="number"
            class="field-input field-input-compact !mt-0 w-16 text-center"
            min="10"
            max="500"
            :value="conversation.aiConfig.maxReplyLen"
            @input="onMaxReplyInput"
          />
          <span class="text-xs text-zinc-400">字</span>
        </div>
      </section>

      <div class="my-4 h-px bg-zinc-200/80" />

      <!-- 快捷游戏：辅助功能，保持低权重 -->
      <section>
        <div class="flex items-center justify-between gap-2">
          <h3 class="flex items-center gap-1.5 text-[12px] font-medium text-zinc-600">
            <Gamepad2 :size="14" class="text-amber-600" />
            快捷游戏
          </h3>
          <span class="text-[11px] text-zinc-400">辅助功能</span>
        </div>
        <p class="mt-1 text-xs leading-5 text-zinc-500">
          游戏状态、题目和得分以服务端为准，同一会话同时只能进行一局。
        </p>
        <p
          v-if="store.messageError"
          class="mt-2 rounded-lg bg-red-50 px-3 py-2 text-xs leading-5 text-red-600"
        >
          {{ store.messageError }}
        </p>
        <div class="mt-2 grid grid-cols-2 gap-1.5">
          <button
            v-for="[type, game] in GAME_ENTRIES"
            :key="type"
            type="button"
            :disabled="conversation.game?.status === 'active' || store.gameLoading"
            class="rounded-lg border border-zinc-200/70 bg-transparent px-2.5 py-1.5 text-left transition hover:border-amber-200 hover:bg-amber-50/60 disabled:cursor-not-allowed disabled:opacity-40"
            @click="store.startGame(type)"
          >
            <span class="block text-xs font-medium text-zinc-600">{{ game.name }}</span>
            <span class="mt-0.5 block truncate text-[11px] text-zinc-400">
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
