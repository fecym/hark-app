<script setup lang="ts">
import { nextTick, ref } from 'vue'
import {
  Archive,
  Check,
  Ellipsis,
  LoaderCircle,
  MessageCircleHeart,
  Pencil,
  Plus,
  RefreshCw,
  Trash2,
  X,
} from '@lucide/vue'
import { getAssistant } from '../data/assistants'
import { formatRelativeTime } from '../lib/format'
import { useChatWorkspaceContext } from '../composables/useChatWorkspace'
import type { ConversationSummary } from '../types/chat'
import UserMenu from './UserMenu.vue'

const emit = defineEmits<{
  new: []
  select: [id: string]
  delete: [id: string]
  archived: [id: string, nextId: string | null]
  close: []
}>()

const store = useChatWorkspaceContext()
const openMenuId = ref<string | null>(null)
const editingId = ref<string | null>(null)
const draftTitle = ref('')
const titleError = ref('')
const savingTitle = ref(false)
const inputRef = ref<HTMLInputElement | null>(null)

function toggleMenu(id: string) {
  openMenuId.value = openMenuId.value === id ? null : id
}

function selectConversation(id: string) {
  openMenuId.value = null
  emit('select', id)
}

async function startRename(conversation: ConversationSummary) {
  openMenuId.value = null
  editingId.value = conversation.id
  draftTitle.value = conversation.title
  titleError.value = ''
  await nextTick()
  inputRef.value?.focus()
  inputRef.value?.select()
}

function cancelRename() {
  editingId.value = null
  draftTitle.value = ''
  titleError.value = ''
}

async function saveRename(conversation: ConversationSummary) {
  if (savingTitle.value) return
  const nextTitle = draftTitle.value.trim()
  if (!nextTitle) {
    titleError.value = '标题不能为空'
    return
  }
  if (nextTitle === conversation.title) {
    cancelRename()
    return
  }

  savingTitle.value = true
  titleError.value = ''
  try {
    await store.renameConversation(conversation.id, nextTitle)
    cancelRename()
  } catch {
    titleError.value = store.titleError || '标题修改失败'
  } finally {
    savingTitle.value = false
  }
}

function handleRenameKeydown(event: KeyboardEvent, conversation: ConversationSummary) {
  if (event.key === 'Enter') {
    event.preventDefault()
    void saveRename(conversation)
  }
  if (event.key === 'Escape') {
    event.preventDefault()
    cancelRename()
  }
}

function requestArchive(conversation: ConversationSummary) {
  openMenuId.value = null
  if (!window.confirm(`归档会话「${conversation.title}」？归档后会从当前列表隐藏。`)) {
    return
  }
  void archiveConversation(conversation)
}

async function archiveConversation(conversation: ConversationSummary) {
  try {
    const nextId = await store.archiveConversation(conversation.id)
    emit('archived', conversation.id, nextId)
  } catch {
    // store.error 会在侧栏显示。
  }
}

function requestDelete(conversation: ConversationSummary) {
  openMenuId.value = null
  if (!window.confirm(`删除会话「${conversation.title}」？此操作不可恢复。`)) return
  emit('delete', conversation.id)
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
          <div class="text-[15px] font-semibold tracking-tight text-stone-800">Hark</div>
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
      <span class="text-[10px] text-stone-400">{{ store.sortedConversations.length }} 个</span>
    </div>

    <nav class="min-h-0 flex-1 overflow-y-auto px-2 pb-3">
      <div
        v-if="store.loadingConversations"
        class="mx-2 mt-3 flex items-center justify-center gap-2 rounded-xl border border-stone-100 px-4 py-6 text-xs text-stone-400"
      >
        <RefreshCw :size="13" class="animate-spin" />
        正在加载会话
      </div>
      <div
        v-else-if="store.error && store.sortedConversations.length === 0"
        class="mx-2 mt-3 rounded-xl border border-red-100 bg-red-50 px-3 py-3 text-[11px] leading-5 text-red-600"
      >
        <p>{{ store.error }}</p>
        <button type="button" class="mt-2 font-medium text-red-700" @click="store.loadConversations">
          重新加载
        </button>
      </div>
      <div
        v-else-if="store.sortedConversations.length === 0"
        class="mx-2 mt-3 rounded-xl border border-dashed border-stone-200 px-4 py-6 text-center text-xs leading-6 text-stone-400"
      >
        还没有对话<br />选个助手开始吧
      </div>

      <div v-else class="space-y-1">
        <p v-if="store.error" class="mb-2 rounded-lg bg-red-50 px-2.5 py-2 text-[10px] leading-5 text-red-600">
          {{ store.error }}
        </p>

        <div
          v-for="conversation in store.sortedConversations"
          :key="conversation.id"
          :class="[
            'group relative flex items-center rounded-xl transition',
            conversation.id === store.currentId
              ? 'bg-blue-50 text-blue-950 shadow-[inset_0_0_0_1px_rgb(191_219_254)]'
              : 'text-stone-700 hover:bg-stone-50',
          ]"
        >
          <template v-if="editingId === conversation.id">
            <div class="min-w-0 flex-1 p-2">
              <input
                ref="inputRef"
                v-model="draftTitle"
                type="text"
                maxlength="100"
                class="w-full rounded-lg border border-blue-300 bg-white px-2 py-1.5 text-[12px] font-medium text-stone-800 outline-none ring-2 ring-blue-100"
                aria-label="修改会话标题"
                @keydown="handleRenameKeydown($event, conversation)"
                @input="titleError = ''"
              />
              <p v-if="titleError" class="mt-1 text-[9px] text-red-500">{{ titleError }}</p>
            </div>
            <button
              type="button"
              class="mr-0.5 grid size-7 shrink-0 place-items-center rounded-lg text-emerald-600 hover:bg-emerald-50 disabled:opacity-50"
              aria-label="保存标题"
              :disabled="savingTitle"
              @click="saveRename(conversation)"
            >
              <LoaderCircle v-if="savingTitle" :size="13" class="animate-spin" />
              <Check v-else :size="13" />
            </button>
            <button
              type="button"
              class="mr-1.5 grid size-7 shrink-0 place-items-center rounded-lg text-stone-400 hover:bg-stone-100"
              aria-label="取消修改"
              :disabled="savingTitle"
              @click="cancelRename"
            >
              <X :size="13" />
            </button>
          </template>

          <template v-else>
            <button
              type="button"
              class="min-w-0 flex-1 px-2.5 py-2.5 text-left"
              @click="selectConversation(conversation.id)"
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
                      v-if="store.sending && store.currentId === conversation.id"
                      class="size-1.5 shrink-0 animate-pulse rounded-full bg-blue-500"
                    />
                  </span>
                  <span class="mt-0.5 flex items-center justify-between gap-2 text-[10px] text-stone-400">
                    <span class="truncate">
                      {{ conversation.messagePreview || getAssistant(conversation.assistantKey).name }}
                    </span>
                    <span class="shrink-0">
                      {{ formatRelativeTime(conversation.lastMessageAt ?? conversation.updatedAt) }}
                    </span>
                  </span>
                </span>
              </div>
            </button>

            <button
              type="button"
              class="mr-1.5 grid size-7 shrink-0 place-items-center rounded-lg text-stone-400 opacity-100 transition hover:bg-stone-100 hover:text-stone-700 focus:opacity-100 sm:opacity-0 sm:group-hover:opacity-100"
              :aria-label="`更多操作：${conversation.title}`"
              @click.stop="toggleMenu(conversation.id)"
            >
              <Ellipsis :size="14" />
            </button>

            <div
              v-if="openMenuId === conversation.id"
              class="absolute right-2 top-10 z-30 w-32 overflow-hidden rounded-xl border border-stone-200 bg-white py-1 shadow-xl shadow-stone-900/10"
              @click.stop
            >
              <button
                type="button"
                class="flex w-full items-center gap-2 px-3 py-2 text-left text-[11px] text-stone-600 hover:bg-stone-50 hover:text-stone-800"
                @click="startRename(conversation)"
              >
                <Pencil :size="12" />
                修改标题
              </button>
              <button
                type="button"
                class="flex w-full items-center gap-2 px-3 py-2 text-left text-[11px] text-stone-600 hover:bg-amber-50 hover:text-amber-700"
                @click="requestArchive(conversation)"
              >
                <Archive :size="12" />
                归档
              </button>
              <button
                type="button"
                class="flex w-full items-center gap-2 px-3 py-2 text-left text-[11px] text-red-500 hover:bg-red-50 hover:text-red-600"
                @click="requestDelete(conversation)"
              >
                <Trash2 :size="12" />
                删除
              </button>
            </div>
          </template>
        </div>
      </div>
    </nav>

    <footer class="border-t border-stone-100 p-3">
      <UserMenu class="mb-2" />
      <p class="px-2.5 text-[10px] leading-5 text-stone-400">会话与消息已同步到你的账号</p>
    </footer>
  </div>
</template>
