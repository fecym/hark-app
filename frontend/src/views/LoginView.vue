<script setup lang="ts">
import { computed, reactive, ref } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import { ArrowRight, Eye, EyeOff, LoaderCircle, LockKeyhole, Mail } from '@lucide/vue'
import AuthShell from '../components/AuthShell.vue'
import { getApiErrorMessage } from '../lib/apiError'
import { useAuthStore } from '../stores/authStore'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

const form = reactive({
  username: '',
  password: '',
})
const showPassword = ref(false)
const submitting = ref(false)
const error = ref('')

const redirectTarget = computed(() => {
  const redirect = route.query.redirect
  return typeof redirect === 'string' && redirect.startsWith('/') ? redirect : '/'
})

async function submit() {
  error.value = ''

  if (!form.username.trim() || !form.password) {
    error.value = '请输入邮箱/手机号和密码'
    return
  }

  submitting.value = true
  try {
    await auth.login({
      username: form.username.trim(),
      password: form.password,
    })
    await router.replace(redirectTarget.value)
  } catch (err) {
    error.value = getApiErrorMessage(err, '登录失败，请检查后端是否启动')
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <AuthShell title="欢迎回来" description="登录后继续你的对话。聊天记录会与账号绑定。">
    <form class="space-y-4" @submit.prevent="submit">
      <label class="field-label">
        邮箱 / 手机号
        <span class="relative mt-1.5 block">
          <Mail :size="15" class="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-stone-300" />
          <input
            v-model="form.username"
            type="text"
            autocomplete="username"
            class="field-input !mt-0 !py-2.5 !pl-9"
            placeholder="邮箱或手机号"
          />
        </span>
      </label>

      <label class="field-label">
        密码
        <span class="relative mt-1.5 block">
          <LockKeyhole :size="15" class="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-stone-300" />
          <input
            v-model="form.password"
            :type="showPassword ? 'text' : 'password'"
            autocomplete="current-password"
            class="field-input !mt-0 !py-2.5 !pl-9 !pr-10"
            placeholder="输入密码"
          />
          <button
            type="button"
            class="absolute right-2 top-1/2 grid size-7 -translate-y-1/2 place-items-center rounded-md text-stone-400 hover:bg-stone-100 hover:text-stone-600"
            :aria-label="showPassword ? '隐藏密码' : '显示密码'"
            @click="showPassword = !showPassword"
          >
            <EyeOff v-if="showPassword" :size="15" />
            <Eye v-else :size="15" />
          </button>
        </span>
      </label>

      <p v-if="error" class="rounded-lg bg-red-50 px-3 py-2 text-[11px] leading-5 text-red-600">
        {{ error }}
      </p>

      <button
        type="submit"
        :disabled="submitting"
        class="button-primary flex w-full items-center justify-center gap-2 py-2.5 disabled:cursor-wait disabled:opacity-60"
      >
        <LoaderCircle v-if="submitting" :size="15" class="animate-spin" />
        {{ submitting ? '正在登录…' : '登录' }}
        <ArrowRight v-if="!submitting" :size="15" />
      </button>
    </form>

    <p class="mt-6 text-center text-xs text-stone-400">
      还没有账号？
      <RouterLink class="font-medium text-blue-600 hover:text-blue-700" to="/register">
        创建账号
      </RouterLink>
    </p>
  </AuthShell>
</template>
