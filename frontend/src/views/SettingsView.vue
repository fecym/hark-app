<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { RouterLink } from 'vue-router'
import {
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  Cpu,
  KeyRound,
  LoaderCircle,
  MessageCircleHeart,
  Pencil,
  Plus,
  Save,
  Sparkles,
  Trash2,
  UserRound,
} from '@lucide/vue'
import { useCatalog } from '../composables/useCatalog'
import { useLlmProfiles } from '../composables/useLlmProfiles'
import { useAuthStore } from '../stores/authStore'
import type { Assistant, ToneTemplate } from '../types/chat'
import type { LlmProfile, LlmProfileInput } from '../types/settings'
import ToneEditor from '../components/ToneEditor.vue'

type SettingsTab = 'account' | 'assistants' | 'tones' | 'llm'

const auth = useAuthStore()
const catalog = useCatalog()
const llm = useLlmProfiles()

const activeTab = ref<SettingsTab>('account')
const toneEditorOpen = ref(false)
const editingTone = ref<ToneTemplate | null>(null)
const actionError = ref('')
const actionMessage = ref('')

const showProfileForm = ref(false)
const editingProfileId = ref<string | null>(null)
const profileForm = reactive<LlmProfileInput>({
  name: '',
  provider: 'openai_compatible',
  apiProtocol: 'chat_completions',
  baseUrl: '',
  apiKey: '',
  model: '',
  timeoutSeconds: 60,
  temperature: null,
  maxOutputTokens: 2048,
  isActive: true,
})

const tabs: Array<{ key: SettingsTab; label: string }> = [
  { key: 'account', label: '账号与资料' },
  { key: 'assistants', label: '助手预设' },
  { key: 'tones', label: '语气模板' },
  { key: 'llm', label: '模型配置' },
]

onMounted(async () => {
  await auth.bootstrap()
  void catalog.loadAssistants()
  void catalog.loadTones()
  void llm.load()
})

function assistantDefaultTone(assistant: Assistant): string {
  return catalog.allTones.find((tone) => tone.key === assistant.defaultToneKey)?.name
    ?? assistant.defaultToneKey
}

function onTemperatureInput(event: Event) {
  const raw = (event.target as HTMLInputElement).value.trim()
  profileForm.temperature = raw === '' ? null : Number(raw)
}

function openNewTone() {
  editingTone.value = null
  toneEditorOpen.value = true
}

function openEditTone(tone: ToneTemplate) {
  editingTone.value = tone
  toneEditorOpen.value = true
}

async function removeTone(tone: ToneTemplate) {
  if (!window.confirm(`删除模板「${tone.name}」？`)) return
  actionError.value = ''
  actionMessage.value = ''
  try {
    await catalog.deleteTone(tone.id)
    actionMessage.value = '模板已删除'
  } catch (error) {
    actionError.value = error instanceof Error ? error.message : '删除模板失败'
  }
}

function resetProfileForm() {
  editingProfileId.value = null
  Object.assign(profileForm, {
    name: '',
    provider: 'openai_compatible',
    apiProtocol: 'chat_completions',
    baseUrl: '',
    apiKey: '',
    model: '',
    timeoutSeconds: 60,
    temperature: null,
    maxOutputTokens: 2048,
    isActive: true,
  })
}

function openCreateProfile() {
  if (llm.profile) return
  resetProfileForm()
  showProfileForm.value = true
}

function openEditProfile(profile: LlmProfile) {
  editingProfileId.value = profile.id
  Object.assign(profileForm, {
    name: profile.name,
    provider: profile.provider,
    apiProtocol: profile.apiProtocol,
    baseUrl: profile.baseUrl,
    apiKey: '',
    model: profile.model,
    timeoutSeconds: profile.timeoutSeconds,
    temperature: profile.temperature ?? null,
    maxOutputTokens: profile.maxOutputTokens,
    isActive: profile.isActive,
  })
  showProfileForm.value = true
}

async function saveProfile() {
  const payload: LlmProfileInput = { ...profileForm, isActive: true }
  if (!payload.apiKey) delete payload.apiKey
  try {
    if (editingProfileId.value) {
      await llm.update(payload)
    } else {
      await llm.create(payload)
    }
    showProfileForm.value = false
    resetProfileForm()
  } catch {
    // useLlmProfiles 已设置错误信息
  }
}

async function deleteProfile() {
  if (!llm.profile) return
  if (!window.confirm(`删除模型配置「${llm.profile.name}」？`)) return

  try {
    await llm.remove()
    showProfileForm.value = false
    resetProfileForm()
  } catch {
    // useLlmProfiles 已设置错误信息
  }
}
</script>

<template>
  <div class="min-h-dvh bg-[#f7f5ef]">
    <header class="border-b border-stone-200/80 bg-white/85 backdrop-blur-xl">
      <div class="mx-auto flex h-16 max-w-5xl items-center gap-3 px-4 sm:px-6">
        <RouterLink to="/" class="icon-button" aria-label="返回聊天">
          <ArrowLeft :size="18" />
        </RouterLink>
        <span class="grid size-8 place-items-center rounded-xl bg-blue-600 text-white">
          <MessageCircleHeart :size="16" />
        </span>
        <span class="text-sm font-semibold text-stone-800">Hark</span>
        <span class="text-stone-300">/</span>
        <span class="text-xs text-stone-500">配置中心</span>
      </div>
    </header>

    <main class="mx-auto max-w-5xl px-4 py-8 sm:px-6 sm:py-10">
      <div>
        <h1 class="text-2xl font-semibold tracking-tight text-stone-800">配置中心</h1>
        <p class="mt-1.5 text-xs text-stone-400">管理账号资料、助手预设、语气模板和全局模型连接。</p>
      </div>

      <div class="mt-6 flex gap-1 overflow-x-auto border-b border-stone-200 pb-px">
        <button
          v-for="tab in tabs"
          :key="tab.key"
          type="button"
          :class="[
            'shrink-0 border-b-2 px-3 py-2 text-xs transition',
            activeTab === tab.key
              ? 'border-blue-500 text-blue-600'
              : 'border-transparent text-stone-400 hover:text-stone-600',
          ]"
          @click="activeTab = tab.key"
        >
          {{ tab.label }}
        </button>
      </div>

      <p v-if="actionError" class="mt-4 rounded-xl bg-red-50 px-3 py-2 text-[11px] text-red-600">{{ actionError }}</p>
      <p v-if="actionMessage" class="mt-4 flex items-center gap-1.5 rounded-xl bg-emerald-50 px-3 py-2 text-[11px] text-emerald-600">
        <CheckCircle2 :size="13" />
        {{ actionMessage }}
      </p>

      <section v-if="activeTab === 'account'" class="mt-5">
        <article class="rounded-2xl border border-stone-200 bg-white p-5 shadow-sm sm:p-6">
          <div class="flex items-center gap-3">
            <span class="grid size-11 place-items-center rounded-xl bg-blue-50 text-blue-600">
              <UserRound :size="19" />
            </span>
            <div>
              <h2 class="text-sm font-semibold text-stone-800">账号与资料</h2>
              <p class="mt-1 text-[11px] text-stone-400">昵称、邮箱、手机号和密码</p>
            </div>
          </div>
          <div class="mt-5 grid gap-3 rounded-xl bg-stone-50 p-4 text-xs text-stone-600 sm:grid-cols-2">
            <p>昵称：{{ auth.user?.displayName || '未登录' }}</p>
            <p>邮箱：{{ auth.user?.email || '-' }}</p>
            <p>手机号：{{ auth.user?.phone || '未绑定' }}</p>
            <p>账号状态：{{ auth.user?.isActive ? '正常' : '已停用' }}</p>
          </div>
          <div class="mt-5 flex flex-wrap gap-2">
            <RouterLink to="/profile" class="button-primary">打开个人中心</RouterLink>
            <RouterLink to="/" class="button-secondary">返回聊天</RouterLink>
          </div>
        </article>

        <article class="mt-5 rounded-2xl border border-stone-200 bg-white p-5 shadow-sm sm:p-6">
          <div class="flex items-start gap-3">
            <span class="grid size-10 shrink-0 place-items-center rounded-xl bg-amber-50 text-amber-600">
              <Sparkles :size="18" />
            </span>
            <div>
              <h2 class="text-sm font-semibold text-stone-800">会话 AI 配置在哪里？</h2>
              <p class="mt-1 text-[11px] leading-6 text-stone-400">
                AI 自称、称呼、语气和回复长度属于某个会话。进入聊天后，在右侧「AI 配置」面板修改；小屏幕点击聊天页右上角的滑块按钮。
              </p>
            </div>
          </div>
        </article>
      </section>

      <section v-else-if="activeTab === 'assistants'" class="mt-5">
        <div class="mb-4 flex items-center justify-between">
          <p class="text-xs text-stone-400">助手预设由后端维护，前端只负责展示和选择。</p>
          <button type="button" class="text-[11px] text-blue-600" @click="catalog.loadAssistants(true)">刷新</button>
        </div>

        <div v-if="catalog.assistantsError" class="mb-3 rounded-xl bg-amber-50 px-3 py-2 text-[11px] text-amber-700">
          {{ catalog.assistantsError }}，当前展示本地备用预设。
        </div>
        <div v-if="catalog.assistantsLoading" class="flex items-center gap-2 text-xs text-stone-400">
          <LoaderCircle :size="14" class="animate-spin" /> 正在加载助手预设…
        </div>
        <div class="grid gap-3 sm:grid-cols-2">
          <article v-for="assistant in catalog.assistants" :key="assistant.key" class="rounded-2xl border border-stone-200 bg-white p-4 shadow-sm">
            <div class="flex items-start gap-3">
              <span class="grid size-10 shrink-0 place-items-center rounded-xl bg-stone-100 text-sm font-semibold text-stone-600">{{ assistant.shortName }}</span>
              <div class="min-w-0 flex-1">
                <h3 class="text-sm font-semibold text-stone-800">{{ assistant.name }}</h3>
                <p class="mt-1 text-[11px] text-stone-400">{{ assistant.description }}</p>
                <p class="mt-3 text-[10px] text-stone-500">默认自称：{{ assistant.defaultAiName || '小记' }}</p>
                <p class="mt-1 text-[10px] text-stone-500">默认语气：{{ assistantDefaultTone(assistant) }}</p>
                <p class="mt-1 text-[10px] text-stone-500">默认回复：{{ assistant.defaultMaxReplyLen }} 字</p>
              </div>
            </div>
            <RouterLink to="/" class="mt-4 flex items-center justify-end gap-1 text-[11px] text-blue-600">
              选择这个助手
              <ArrowRight :size="12" />
            </RouterLink>
          </article>
        </div>
      </section>

      <section v-else-if="activeTab === 'tones'" class="mt-5">
        <div class="flex items-center justify-between">
          <p class="text-xs text-stone-400">内置模板只读，自定义模板保存到你的账号。</p>
          <button type="button" class="button-primary flex items-center gap-1.5" @click="openNewTone">
            <Plus :size="13" />
            新建模板
          </button>
        </div>

        <div v-if="catalog.tonesError" class="mt-3 rounded-xl bg-amber-50 px-3 py-2 text-[11px] text-amber-700">{{ catalog.tonesError }}</div>
        <h2 class="mt-6 text-xs font-semibold text-stone-600">内置模板</h2>
        <div class="mt-2 grid gap-2 sm:grid-cols-2">
          <div v-for="tone in catalog.builtinTones" :key="tone.id" class="rounded-xl border border-stone-200 bg-white p-3">
            <p class="text-xs font-medium text-stone-700">{{ tone.name }}</p>
            <p class="mt-1 line-clamp-2 text-[10px] leading-5 text-stone-400">{{ tone.description }}</p>
          </div>
        </div>

        <h2 class="mt-6 text-xs font-semibold text-stone-600">我的模板</h2>
        <div v-if="catalog.customTones.length === 0" class="mt-2 rounded-xl border border-dashed border-stone-200 bg-white p-6 text-center text-[11px] text-stone-400">
          还没有自定义语气模板
        </div>
        <div class="mt-2 space-y-2">
          <article v-for="tone in catalog.customTones" :key="tone.id" class="flex items-start gap-3 rounded-xl border border-stone-200 bg-white p-3">
            <div class="min-w-0 flex-1">
              <p class="text-xs font-medium text-stone-700">{{ tone.name }}</p>
              <p class="mt-1 text-[10px] leading-5 text-stone-400">{{ tone.description }}</p>
            </div>
            <button type="button" class="icon-button" aria-label="编辑" @click="openEditTone(tone)"><Pencil :size="13" /></button>
            <button type="button" class="icon-button hover:!text-red-500" aria-label="删除" @click="removeTone(tone)"><Trash2 :size="13" /></button>
          </article>
        </div>
      </section>

      <section v-else class="mt-5">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 class="text-base font-semibold text-stone-800">全局模型配置</h2>
            <p class="mt-1 text-[11px] text-stone-400">当前版本只维护一份默认模型配置。API Key 只保存加密值，不会回显。</p>
          </div>
          <button v-if="!llm.loading && !llm.profile && !showProfileForm" type="button" class="button-primary flex items-center gap-1.5" @click="openCreateProfile">
            <Plus :size="14" />
            添加配置
          </button>
        </div>

        <p v-if="llm.error" class="mt-3 rounded-xl bg-red-50 px-3 py-2 text-[11px] text-red-600">{{ llm.error }}</p>
        <p v-if="llm.message" class="mt-3 flex items-center gap-1.5 rounded-xl bg-emerald-50 px-3 py-2 text-[11px] text-emerald-600">
          <CheckCircle2 :size="13" />
          {{ llm.message }}
        </p>

        <div v-if="showProfileForm" class="mt-4 rounded-2xl border border-blue-200 bg-white p-5 shadow-sm">
          <h3 class="text-sm font-semibold text-stone-800">{{ editingProfileId ? '编辑模型配置' : '添加模型配置' }}</h3>
          <div class="mt-4 grid gap-4 sm:grid-cols-2">
            <label class="field-label">名称<input v-model="profileForm.name" class="field-input" placeholder="例如：默认模型" /></label>
            <label class="field-label">Provider<input v-model="profileForm.provider" class="field-input" placeholder="openai_compatible" /></label>
            <label class="field-label">
              API 协议
              <select v-model="profileForm.apiProtocol" class="field-input">
                <option value="chat_completions">Chat Completions（兼容性更好）</option>
                <option value="responses">Responses</option>
              </select>
            </label>
            <label class="field-label sm:col-span-2">Base URL<input v-model="profileForm.baseUrl" class="field-input" placeholder="https://provider.example/v1" /></label>
            <label class="field-label">模型名称<input v-model="profileForm.model" class="field-input" placeholder="model-name" /></label>
            <label class="field-label">
              API Key
              <input v-model="profileForm.apiKey" type="password" class="field-input" :placeholder="editingProfileId ? '留空则不修改' : '输入 API Key'" />
            </label>
            <label class="field-label">超时秒数<input v-model.number="profileForm.timeoutSeconds" type="number" class="field-input" /></label>
            <label class="field-label">
              Temperature（可选）
              <input
                :value="profileForm.temperature ?? ''"
                type="number"
                min="0"
                max="2"
                step="0.1"
                class="field-input"
                placeholder="留空使用模型默认值"
                @input="onTemperatureInput"
              />
            </label>
            <label class="field-label">最大输出 tokens<input v-model.number="profileForm.maxOutputTokens" type="number" class="field-input" /></label>
          </div>
          <div class="mt-5 flex justify-end gap-2">
            <button type="button" class="button-secondary" :disabled="llm.saving" @click="showProfileForm = false">取消</button>
            <button type="button" class="button-primary flex items-center gap-1.5" :disabled="llm.saving" @click="saveProfile">
              <LoaderCircle v-if="llm.saving" :size="13" class="animate-spin" />
              <Save v-else :size="13" />
              保存
            </button>
          </div>
        </div>

        <div v-if="llm.loading" class="mt-4 flex items-center gap-2 text-xs text-stone-400">
          <LoaderCircle :size="14" class="animate-spin" /> 正在加载模型配置…
        </div>
        <div v-else-if="!llm.profile" class="mt-4 rounded-2xl border border-dashed border-stone-200 bg-white p-8 text-center text-xs leading-6 text-stone-400">
          还没有默认模型配置。添加配置后会自动启用并设为默认。
        </div>
        <article v-else class="mt-4 rounded-2xl border border-stone-200 bg-white p-4 shadow-sm sm:p-5">
          <div class="flex flex-wrap items-start gap-3">
            <span class="grid size-10 place-items-center rounded-xl bg-stone-100 text-stone-500"><Cpu :size="18" /></span>
            <div class="min-w-0 flex-1">
              <div class="flex flex-wrap items-center gap-2">
                <h3 class="text-sm font-semibold text-stone-800">{{ llm.profile.name }}</h3>
                <span class="rounded-full bg-blue-50 px-2 py-0.5 text-[9px] font-medium text-blue-600">默认配置</span>
                <span class="rounded-full bg-emerald-50 px-2 py-0.5 text-[9px] text-emerald-600">已启用</span>
              </div>
              <p class="mt-1 truncate text-[11px] text-stone-400">{{ llm.profile.baseUrl }}</p>
              <p class="mt-1 text-[11px] text-stone-500">{{ llm.profile.provider }} · {{ llm.profile.model }} · {{ llm.profile.apiProtocol }}</p>
              <p class="mt-1 flex items-center gap-1 text-[10px] text-stone-400">
                <KeyRound :size="11" />
                {{ llm.profile.hasApiKey ? `API Key ****${llm.profile.apiKeyLast4 || ''}` : '未配置 API Key' }}
              </p>
            </div>
            <div class="flex flex-wrap items-center gap-1">
              <button type="button" class="icon-button" aria-label="编辑" @click="openEditProfile(llm.profile)"><Pencil :size="13" /></button>
              <button type="button" class="icon-button hover:!text-red-500" aria-label="删除" @click="deleteProfile"><Trash2 :size="13" /></button>
            </div>
          </div>
        </article>
      </section>
    </main>

    <ToneEditor :open="toneEditorOpen" :tone="editingTone" @close="toneEditorOpen = false" />
  </div>
</template>
