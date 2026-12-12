<script setup lang="ts">
import { onBeforeUnmount, watch } from 'vue'
import { X } from '@lucide/vue'

const props = withDefaults(
  defineProps<{
    open: boolean
    title: string
    description?: string
    widthClass?: string
  }>(),
  {
    description: '',
    widthClass: 'max-w-md',
  },
)

const emit = defineEmits<{
  close: []
}>()

function handleKeydown(event: KeyboardEvent) {
  if (event.key === 'Escape') emit('close')
}

watch(
  () => props.open,
  (open) => {
    if (open) {
      document.addEventListener('keydown', handleKeydown)
      document.body.style.overflow = 'hidden'
    } else {
      document.removeEventListener('keydown', handleKeydown)
      document.body.style.overflow = ''
    }
  },
  { immediate: true },
)

onBeforeUnmount(() => {
  document.removeEventListener('keydown', handleKeydown)
  document.body.style.overflow = ''
})
</script>

<template>
  <Teleport to="body">
    <Transition name="modal">
      <div
        v-if="open"
        class="fixed inset-0 z-50 flex items-center justify-center bg-stone-950/30 p-4 backdrop-blur-[2px]"
        role="presentation"
        @mousedown.self="emit('close')"
      >
        <section
          role="dialog"
          aria-modal="true"
          aria-labelledby="modal-title"
          :class="[
            'max-h-[85vh] w-full overflow-y-auto rounded-2xl border border-stone-200 bg-white p-5 shadow-2xl shadow-stone-900/10',
            widthClass,
          ]"
        >
          <div class="flex items-start justify-between gap-4">
            <div>
              <h2 id="modal-title" class="text-base font-semibold text-stone-800">
                {{ title }}
              </h2>
              <p v-if="description" class="mt-1 text-xs leading-5 text-stone-500">
                {{ description }}
              </p>
            </div>
            <button
              type="button"
              class="icon-button -mr-1 -mt-1"
              aria-label="关闭"
              @click="emit('close')"
            >
              <X :size="17" />
            </button>
          </div>
          <div class="mt-5">
            <slot />
          </div>
        </section>
      </div>
    </Transition>
  </Teleport>
</template>
