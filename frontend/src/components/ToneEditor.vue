<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { LoaderCircle } from '@lucide/vue'
import { useCatalog } from '../composables/useCatalog'
import type { ToneTemplate } from '../types/chat'
import Modal from './Modal.vue'

const props = defineProps<{
  open: boolean
  tone: ToneTemplate | null
}>()

const emit = defineEmits<{
  close: []
}>()

const catalog = useCatalog()
const name = ref('')
const description = ref('')
const error = ref('')
const saving = ref(false)

const title = computed(() => (props.tone ? '编辑语气模板' : '新建语气模板'))
const allTones = computed(() => catalog.allTones)

watch(
  () => [props.open, props.tone] as const,
  ([open]) => {
    if (!open) return
    name.value = props.tone?.name ?? ''
    description.value = props.tone?.description ?? ''
    error.value = ''
  },
)

async function saveTone() {
  const nextName = name.value.trim()
  const nextDescription = description.value.trim()

  if (!nextName) {
    error.value = '给模板起个名字'
    return
  }
  if (!nextDescription) {
    error.value = '描述不能为空'
    return
  }
  if (Array.from(nextName).length > 12) {
    error.value = '名称最多 12 个字'
    return
  }

  const duplicated = allTones.value.some(
    (item) => item.id !== props.tone?.id && item.name === nextName,
  )
  if (duplicated) {
    error.value = '已有同名模板'
    return
  }

  saving.value = true
  error.value = ''
  try {
    const payload = { name: nextName, description: nextDescription }
    if (props.tone) {
      await catalog.updateTone(props.tone.id, payload)
    } else {
      await catalog.createTone(payload)
    }
    emit('close')
  } catch (err) {
    error.value = err instanceof Error ? err.message : '保存模板失败'
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <Modal
    :open="open"
    :title="title"
    description="模板保存到账号，换设备后仍然可以使用。"
    @close="emit('close')"
  >
    <div class="space-y-4">
      <label class="field-label">
        模板名称
        <input
          v-model="name"
          class="field-input"
          maxlength="12"
          placeholder="比如：温柔的深夜电台"
          @input="error = ''"
        />
      </label>
      <label class="field-label">
        风格描述
        <textarea
          v-model="description"
          class="field-textarea min-h-28"
          maxlength="1000"
          placeholder="例如：语气轻一点，多用短句，像深夜电台主持人，会叫用户慢慢来。"
          @input="error = ''"
        />
      </label>
      <p class="min-h-4 text-xs text-red-500">{{ error }}</p>
      <div class="flex justify-end gap-2">
        <button type="button" class="button-secondary" :disabled="saving" @click="emit('close')">
          取消
        </button>
        <button type="button" class="button-primary flex items-center gap-1.5" :disabled="saving" @click="saveTone">
          <LoaderCircle v-if="saving" :size="13" class="animate-spin" />
          {{ saving ? '保存中…' : '保存模板' }}
        </button>
      </div>
    </div>
  </Modal>
</template>
