import { reactive, ref } from 'vue'
import { llmProfilesApi } from '../services/llmProfiles'
import type {
  LlmProfile,
  LlmProfileInput,
  LlmProfileTestResult,
} from '../types/settings'

export function useLlmProfiles() {
  const profiles = ref<LlmProfile[]>([])
  const loading = ref(false)
  const saving = ref(false)
  const testingId = ref<string | null>(null)
  const error = ref('')
  const message = ref('')
  const testResults = ref<Record<string, LlmProfileTestResult>>({})

  async function load() {
    loading.value = true
    error.value = ''
    try {
      profiles.value = await llmProfilesApi.list()
    } catch (err) {
      error.value = err instanceof Error ? err.message : '模型配置加载失败'
    } finally {
      loading.value = false
    }
  }

  async function create(payload: LlmProfileInput) {
    saving.value = true
    error.value = ''
    message.value = ''
    try {
      const profile = await llmProfilesApi.create(payload)
      profiles.value = [profile, ...profiles.value]
      message.value = '模型配置已创建'
      return profile
    } catch (err) {
      error.value = err instanceof Error ? err.message : '创建模型配置失败'
      throw err
    } finally {
      saving.value = false
    }
  }

  async function update(id: string, payload: Partial<LlmProfileInput>) {
    saving.value = true
    error.value = ''
    message.value = ''
    try {
      const profile = await llmProfilesApi.update(id, payload)
      profiles.value = profiles.value.map((item) => (item.id === id ? profile : item))
      message.value = '模型配置已更新'
      return profile
    } catch (err) {
      error.value = err instanceof Error ? err.message : '更新模型配置失败'
      throw err
    } finally {
      saving.value = false
    }
  }

  async function remove(id: string) {
    error.value = ''
    message.value = ''
    try {
      await llmProfilesApi.remove(id)
      profiles.value = profiles.value.filter((item) => item.id !== id)
      message.value = '模型配置已停用'
    } catch (err) {
      error.value = err instanceof Error ? err.message : '停用模型配置失败'
      throw err
    }
  }

  async function setDefault(id: string) {
    error.value = ''
    message.value = ''
    try {
      await llmProfilesApi.setDefault(id)
      profiles.value = profiles.value.map((item) => ({
        ...item,
        isDefault: item.id === id,
      }))
      message.value = '默认模型已切换'
    } catch (err) {
      error.value = err instanceof Error ? err.message : '设置默认模型失败'
      throw err
    }
  }

  async function test(id: string) {
    testingId.value = id
    error.value = ''
    try {
      testResults.value[id] = await llmProfilesApi.test(id)
    } catch (err) {
      testResults.value[id] = {
        success: false,
        message: err instanceof Error ? err.message : '连接测试失败',
      }
    } finally {
      testingId.value = null
    }
  }

  return reactive({
    profiles,
    loading,
    saving,
    testingId,
    error,
    message,
    testResults,
    load,
    create,
    update,
    remove,
    setDefault,
    test,
  })
}
