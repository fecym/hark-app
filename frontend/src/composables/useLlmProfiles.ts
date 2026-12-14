import { reactive, ref } from 'vue'
import { createLlmProfile, deleteLlmProfile, getDefaultLlmProfile, setDefaultLlmProfile, updateLlmProfile } from '../api/llmProfiles'
import type { LlmProfile, LlmProfileInput } from '../types/settings'

export function useLlmProfiles() {
  const profile = ref<LlmProfile | null>(null)
  const loading = ref(false)
  const saving = ref(false)
  const error = ref('')
  const message = ref('')

  async function load() {
    loading.value = true
    error.value = ''
    try {
      profile.value = await getDefaultLlmProfile()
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
      const created = await createLlmProfile({
        ...payload,
        isActive: true,
      })
      profile.value = await setDefaultLlmProfile(created.id)
      message.value = '模型配置已创建并设为默认'
      return profile.value
    } catch (err) {
      error.value = err instanceof Error ? err.message : '创建模型配置失败'
      throw err
    } finally {
      saving.value = false
    }
  }

  async function update(payload: Partial<LlmProfileInput>) {
    if (!profile.value) {
      throw new Error('当前没有可更新的模型配置')
    }

    saving.value = true
    error.value = ''
    message.value = ''
    try {
      profile.value = await updateLlmProfile(profile.value.id, {
        ...payload,
        isActive: true,
      })
      message.value = '模型配置已更新'
      return profile.value
    } catch (err) {
      error.value = err instanceof Error ? err.message : '更新模型配置失败'
      throw err
    } finally {
      saving.value = false
    }
  }

  async function remove() {
    if (!profile.value) return

    error.value = ''
    message.value = ''
    try {
      await deleteLlmProfile(profile.value.id)
      profile.value = null
      message.value = '模型配置已删除'
    } catch (err) {
      error.value = err instanceof Error ? err.message : '删除模型配置失败'
      throw err
    }
  }

  return reactive({
    profile,
    loading,
    saving,
    error,
    message,
    load,
    create,
    update,
    remove,
  })
}
