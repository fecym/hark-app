<script setup lang="ts">
import { reactive, ref } from 'vue'
import { RouterLink, useRouter } from 'vue-router'
import {
  ArrowRight,
  Eye,
  EyeOff,
  LoaderCircle,
  LockKeyhole,
  Mail,
  UserRound,
} from '@lucide/vue'
import AuthShell from '../components/AuthShell.vue'
import { getApiErrorMessage } from '../lib/apiError'
import { useAuthStore } from '../stores/authStore'

const router = useRouter()
const auth = useAuthStore()

const form = reactive({
  displayName: '',
  email: '',
  password: '',
  confirmPassword: '',
})
const showPassword = ref(false)
const submitting = ref(false)
const error = ref('')

function validate(): string {
  if (!form.displayName.trim()) return '给自己取一个昵称'
  if (!form.email.trim()) return '请输入邮箱'
  if (form.password.length < 6) return '密码至少需要 6 个字符'
  if (form.password !== form.confirmPassword) return '两次输入的密码不一致'
  return ''
}

async function submit() {
  error.value = validate()
  if (error.value) return

  submitting.value = true
  try {
    await auth.register({
      displayName: form.displayName.trim(),
      email: form.email.trim(),
      password: form.password,
    })
    await router.replace('/profile')
  } catch (err) {
    error.value = getApiErrorMessage(err, '注册失败，请检查后端是否启动')
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <AuthShell title="创建账号" description="只需要一个邮箱，就可以保存你的对话和偏好。">
    <form class="space-y-4" @submit.prevent="submit">
      <label class="field-label">
        昵称
        <span class="relative mt-1.5 block">
          <UserRound :size="15" class="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-stone-300" />
          <input
            v-model="form.displayName"
            type="text"
            autocomplete="nickname"
            maxlength="50"
            class="field-input !mt-0 !py-2.5 !pl-9"
            placeholder="怎么称呼你"
          />
        </span>
      </label>

      <label class="field-label">
        邮箱
        <span class="relative mt-1.5 block">
          <Mail :size="15" class="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-stone-300" />
          <input
            v-model="form.email"
            type="email"
            autocomplete="email"
            class="field-input !mt-0 !py-2.5 !pl-9"
            placeholder="you@example.com"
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
            autocomplete="new-password"
            class="field-input !mt-0 !py-2.5 !pl-9 !pr-10"
            placeholder="至少 6 个字符"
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

      <label class="field-label">
        确认密码
        <input
          v-model="form.confirmPassword"
          :type="showPassword ? 'text' : 'password'"
          autocomplete="new-password"
          class="field-input"
          placeholder="再输入一次"
        />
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
        {{ submitting ? '正在创建…' : '创建账号' }}
        <ArrowRight v-if="!submitting" :size="15" />
      </button>
    </form>

    <p class="mt-5 text-center text-[10px] leading-5 text-stone-400">
      注册即表示你同意服务条款和隐私说明。
    </p>
    <p class="mt-2 text-center text-xs text-stone-400">
      已经有账号？
      <RouterLink class="font-medium text-blue-600 hover:text-blue-700" to="/login">
        去登录
      </RouterLink>
    </p>
  </AuthShell>
</template>
