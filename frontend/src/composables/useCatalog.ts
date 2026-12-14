import { computed, reactive, ref } from 'vue'
import { ASSISTANTS } from '../data/assistants'
import { BUILTIN_TONES } from '../data/tones'
import { listAssistants } from '../api/assistants'
import { getAccessToken } from '../services/token'
import { createTone as createToneRequest, deleteTone as deleteToneRequest, listTones, updateTone as updateToneRequest, type ToneWriteInput } from '../api/tones'
import type { Assistant, ToneTemplate } from '../types/chat'

/**
 * 助手和语气模板是功能级共享数据，不需要进入全局 Pinia。
 *
 * 通过模块级 ref 做单例缓存：
 * - AssistantPicker / ChatView 共享 assistants；
 * - ConfigPanel / ToneEditor 共享 builtinTones、customTones；
 * - 请求编排放在 composable，store 只保留全局用户/会话状态。
 */
const assistants = ref<Assistant[]>(ASSISTANTS)
const builtinTones = ref<ToneTemplate[]>(BUILTIN_TONES)
const customTones = ref<ToneTemplate[]>([])
const assistantsLoaded = ref(false)
const tonesLoaded = ref(false)
const assistantsLoading = ref(false)
const tonesLoading = ref(false)
const assistantsError = ref('')
const tonesError = ref('')

const allTones = computed(() => [...builtinTones.value, ...customTones.value])

async function loadAssistants(force = false) {
  if (assistantsLoading.value) return
  if (assistantsLoaded.value && !force) return

  assistantsLoading.value = true
  assistantsError.value = ''
  try {
    const data = await listAssistants()
    if (data.length) assistants.value = data
    assistantsLoaded.value = true
  } catch (error) {
    assistantsError.value =
      error instanceof Error ? error.message : '助手列表加载失败'
  } finally {
    assistantsLoading.value = false
  }
}

async function loadTones(force = false) {
  if (tonesLoading.value) return
  if (tonesLoaded.value && !force) return

  if (!getAccessToken()) {
    customTones.value = []
    tonesLoaded.value = false
    tonesError.value = '登录后可同步和管理自定义语气'
    return
  }

  tonesLoading.value = true
  tonesError.value = ''
  try {
    const tones = await listTones()
    builtinTones.value = tones.filter((tone) => tone.isBuiltin)
    customTones.value = tones.filter((tone) => !tone.isBuiltin)
    tonesLoaded.value = true
  } catch (error) {
    tonesError.value = error instanceof Error ? error.message : '语气模板加载失败'
  } finally {
    tonesLoading.value = false
  }
}

async function createTone(payload: ToneWriteInput) {
  const tone = await createToneRequest(payload)
  customTones.value = [tone, ...customTones.value]
  tonesLoaded.value = true
  return tone
}

async function updateTone(id: string, payload: ToneWriteInput) {
  const tone = await updateToneRequest(id, payload)
  customTones.value = customTones.value.map((item) => (item.id === id ? tone : item))
  return tone
}

async function deleteTone(id: string) {
  await deleteToneRequest(id)
  customTones.value = customTones.value.filter((tone) => tone.id !== id)
}

export function useCatalog() {
  return reactive({
    assistants,
    builtinTones,
    customTones,
    allTones,
    assistantsLoaded,
    tonesLoaded,
    assistantsLoading,
    tonesLoading,
    assistantsError,
    tonesError,
    loadAssistants,
    loadTones,
    createTone,
    updateTone,
    deleteTone,
  })
}
