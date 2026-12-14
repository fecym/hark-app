<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { LoaderCircle, MessageCircleHeart, Plus, SlidersHorizontal } from '@lucide/vue'
import AssistantPicker from '../components/AssistantPicker.vue'
import ChatHeader from '../components/ChatHeader.vue'
import Composer from '../components/Composer.vue'
import ConfigPanel from '../components/ConfigPanel.vue'
import ConversationSidebar from '../components/ConversationSidebar.vue'
import GameBar from '../components/GameBar.vue'
import MessageList from '../components/MessageList.vue'
import { useCatalog } from '../composables/useCatalog'
import { ApiError } from '../services/http'
import { provideChatWorkspace } from '../composables/useChatWorkspace'
import type { AssistantKey } from '../types/chat'

const route = useRoute()
const router = useRouter()
const store = provideChatWorkspace()
const catalog = useCatalog()
const pickerOpen = ref(false)
const routeReady = ref(false)
const creatingConversation = ref(false)
const conversation = computed(() => store.currentConversation)

async function syncRoute(id: string | undefined) {
  if (!id) {
    store.clearCurrent()
    return
  }
  if (store.currentConversation?.id === id) return

  try {
    await store.loadConversation(id)
  } catch (error) {
    if (error instanceof ApiError && (error.status === 403 || error.status === 404)) {
      await router.replace('/')
    }
  }
}

onMounted(async () => {
  void catalog.loadAssistants()
  try {
    await store.loadConversations()
  } catch {
    // 侧栏会展示加载错误和重试入口。
  }
  routeReady.value = true
  const id = route.params.conversationId
  await syncRoute(typeof id === 'string' ? id : undefined)
})

watch(
  () => route.params.conversationId,
  async (id) => {
    if (!routeReady.value) return
    await syncRoute(typeof id === 'string' ? id : undefined)
  },
)

onBeforeUnmount(() => {
  void store.flushConfig()
  store.stopStreaming()
})

async function pickAssistant(key: AssistantKey) {
  if (creatingConversation.value) return
  creatingConversation.value = true
  try {
    const id = await store.createConversation(key)
    pickerOpen.value = false
    await router.push(`/c/${id}`)
  } catch {
    // Store 已保存错误信息，保留选择器让用户重试。
  } finally {
    creatingConversation.value = false
  }
}

function selectConversation(id: string) {
  if (!id) {
    void router.push('/')
    return
  }
  const isCurrent = id === store.currentId
  // 立即高亮目标会话，避免等待详情请求完成才切换选中状态。
  store.highlightConversation(id)
  if (isCurrent) return
  void router.push(`/c/${id}`)
}

async function handleArchived(id: string, nextId: string | null) {
  if (route.params.conversationId !== id) return
  await router.push(nextId ? `/c/${nextId}` : '/')
}

async function deleteConversation(id: string) {
  try {
    const nextId = await store.removeConversation(id)
    if (route.params.conversationId === id) {
      await router.push(nextId ? `/c/${nextId}` : '/')
    }
  } catch {
    // Store 错误会在侧栏显示。
  }
}
</script>

<template>
  <div class="relative flex h-dvh overflow-hidden bg-[#f7f5ef] text-stone-700">
    <button
      v-if="store.sidebarOpen"
      type="button"
      aria-label="关闭会话列表"
      class="fixed inset-0 z-30 bg-stone-950/20 backdrop-blur-[1px] lg:hidden"
      @click="store.sidebarOpen = false"
    />

    <aside
      :class="[
        'fixed inset-y-0 left-0 z-40 transform shadow-2xl transition-transform duration-200 lg:static lg:z-auto lg:translate-x-0 lg:shadow-none',
        store.sidebarOpen ? 'translate-x-0' : '-translate-x-full',
      ]"
    >
      <ConversationSidebar
        @new="pickerOpen = true"
        @select="selectConversation"
        @delete="deleteConversation"
        @archived="handleArchived"
        @close="store.sidebarOpen = false"
      />
    </aside>

    <main class="flex min-w-0 flex-1 flex-col bg-[#fbfaf7]">
      <ChatHeader
        :conversation="conversation"
        @open-sidebar="store.sidebarOpen = true"
        @open-config="store.configOpen = true"
      />

      <p
        v-if="store.messageError && !store.configOpen"
        class="border-b border-red-100 bg-red-50 px-4 py-2 text-center text-[11px] text-red-600"
      >
        {{ store.messageError }}
      </p>

      <div
        v-if="store.loadingConversation"
        class="flex flex-1 flex-col items-center justify-center gap-3 text-xs text-stone-400"
      >
        <LoaderCircle :size="22" class="animate-spin text-blue-500" />
        正在加载会话…
      </div>

      <template v-else-if="conversation">
        <GameBar
          v-if="conversation.game?.status === 'active'"
          :game="conversation.game"
          :loading="store.gameLoading"
          @hint="store.requestGameHint"
          @exit="store.exitGame"
        />
        <MessageList
          :conversation="conversation"
          :has-more="store.messagesHasMore"
          :loading-older="store.loadingOlder"
          @load-older="store.loadOlderMessages"
        />
        <Composer :conversation="conversation" />
      </template>

      <div
        v-else
        class="flex flex-1 flex-col items-center justify-center px-6 text-center"
      >
        <span class="grid size-16 place-items-center rounded-3xl bg-blue-50 text-blue-500 shadow-sm shadow-blue-500/10">
          <MessageCircleHeart :size="28" />
        </span>
        <h2 class="mt-5 text-lg font-semibold tracking-tight text-stone-700">
          今天想从哪里说起？
        </h2>
        <p class="mt-2 max-w-xs text-xs leading-6 text-stone-400">
          选一个助手，或者只是把此刻脑子里的一句话放下来。
        </p>
        <p v-if="store.error" class="mt-3 max-w-sm text-[11px] leading-5 text-red-500">
          {{ store.error }}
        </p>
        <button
          type="button"
          class="button-primary mt-5 flex items-center gap-1.5"
          @click="pickerOpen = true"
        >
          <Plus :size="15" />
          新建对话
        </button>
      </div>
    </main>

    <button
      v-if="store.configOpen && conversation"
      type="button"
      aria-label="关闭 AI 配置"
      class="fixed inset-0 z-30 bg-stone-950/20 backdrop-blur-[1px] xl:hidden"
      @click="store.configOpen = false"
    />

    <aside
      :class="[
        'fixed inset-y-0 right-0 z-40 transform shadow-2xl transition-transform duration-200 xl:static xl:z-auto xl:translate-x-0 xl:shadow-none',
        store.configOpen ? 'translate-x-0' : 'translate-x-full',
      ]"
    >
      <ConfigPanel
        v-if="conversation"
        :conversation="conversation"
        @close="store.configOpen = false"
      />
      <div v-else class="flex h-full w-[320px] flex-col border-l border-stone-200/80 bg-white/90">
        <header class="flex h-16 items-center border-b border-stone-100 px-4 text-sm font-semibold text-stone-800">
          AI 配置
        </header>
        <div class="flex flex-1 flex-col items-center justify-center px-6 text-center text-stone-400">
          <SlidersHorizontal :size="24" class="text-stone-300" />
          <p class="mt-3 text-xs">选中会话后可配置</p>
        </div>
      </div>
    </aside>

    <AssistantPicker
      :open="pickerOpen"
      :creating="creatingConversation"
      :error="store.error"
      @close="pickerOpen = false"
      @pick="pickAssistant"
    />
  </div>
</template>
