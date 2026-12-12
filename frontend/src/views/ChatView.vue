<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { MessageCircleHeart, Plus, SlidersHorizontal } from '@lucide/vue'
import AssistantPicker from '../components/AssistantPicker.vue'
import ChatHeader from '../components/ChatHeader.vue'
import Composer from '../components/Composer.vue'
import ConfigPanel from '../components/ConfigPanel.vue'
import ConversationSidebar from '../components/ConversationSidebar.vue'
import GameBar from '../components/GameBar.vue'
import MessageList from '../components/MessageList.vue'
import { useCatalog } from '../composables/useCatalog'
import { useChatStore } from '../stores/chatStore'
import type { AssistantKey } from '../types/chat'

const route = useRoute()
const router = useRouter()
const store = useChatStore()
const catalog = useCatalog()
const pickerOpen = ref(false)
const conversation = computed(() => store.currentConversation)

watch(
  () => route.params.conversationId,
  (id) => {
    if (typeof id !== 'string') return
    const exists = store.conversations.some((item) => item.id === id)
    if (exists) {
      store.selectConversation(id)
    } else {
      void router.replace('/')
    }
  },
  { immediate: true },
)

function pickAssistant(key: AssistantKey) {
  const preset = catalog.assistants.find((assistant) => assistant.key === key)
  const id = store.createConversation(key, preset)
  pickerOpen.value = false
  void router.push(`/c/${id}`)
}

function selectConversation(id: string) {
  if (!id) {
    void router.push('/')
    return
  }
  if (id === store.currentId) {
    store.selectConversation(id)
    return
  }
  void router.push(`/c/${id}`)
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
        @close="store.sidebarOpen = false"
      />
    </aside>

    <main class="flex min-w-0 flex-1 flex-col bg-[#fbfaf7]">
      <ChatHeader
        :conversation="conversation"
        @open-sidebar="store.sidebarOpen = true"
        @open-config="store.configOpen = true"
      />

      <template v-if="conversation">
        <GameBar
          v-if="conversation.game"
          :game="conversation.game"
          @exit="store.exitGame"
        />
        <MessageList :conversation="conversation" />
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
      @close="pickerOpen = false"
      @pick="pickAssistant"
    />
  </div>
</template>
