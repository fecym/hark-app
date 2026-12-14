<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { RouterLink, useRouter } from 'vue-router'
import {
  ArrowLeft,
  CalendarDays,
  CheckCircle2,
  KeyRound,
  LoaderCircle,
  LogOut,
  Mail,
  MessageCircleHeart,
  Save,
  ShieldCheck,
  Smartphone,
  UserRound,
} from '@lucide/vue'
import { changePassword as changePasswordRequest } from '../api/auth'
import { updateProfile as updateProfileRequest } from '../api/users'
import { ApiError } from '../services/http'
import { useAuthStore } from '../stores/authStore'

const router = useRouter()
const auth = useAuthStore()
const user = computed(() => auth.user)
const displayName = ref('')
const phone = ref('')

watch(
  user,
  (value) => {
    displayName.value = value?.displayName ?? ''
    phone.value = value?.phone ?? ''
  },
  { immediate: true },
)

const profileMessage = ref('')
const profileError = ref('')
const savingProfile = ref(false)

const passwordForm = reactive({
  oldPassword: '',
  newPassword: '',
  confirmPassword: '',
})
const passwordMessage = ref('')
const passwordError = ref('')
const savingPassword = ref(false)
const loggingOut = ref(false)


const avatarInitial = computed(() => {
  return Array.from(user.value?.displayName.trim() || user.value?.email || '小')[0] ?? '小'
})

const joinedAt = computed(() => {
  if (!user.value?.createdAt) return '刚刚加入'
  return new Intl.DateTimeFormat('zh-CN', {
    year: 'numeric',
    month: 'long',
    day: 'numeric',
  }).format(new Date(user.value.createdAt))
})

async function saveProfile() {
  profileMessage.value = ''
  profileError.value = ''
  const name = displayName.value.trim()
  if (!name) {
    profileError.value = '昵称不能为空'
    return
  }

  if (phone.value.trim() && !/^1[3-9]\d{9}$/.test(phone.value.trim())) {
    profileError.value = '请输入正确的 11 位手机号'
    return
  }

  savingProfile.value = true
  try {
    if (!user.value) return
    await updateProfileRequest({
      displayName: name,
      phone: phone.value.trim() || null,
    }, user.value.id)
    await auth.getUser()
    profileMessage.value = '个人信息已保存'
  } catch (error) {
    profileError.value =
      error instanceof ApiError ? error.message : '保存失败，请稍后重试'
  } finally {
    savingProfile.value = false
  }
}

async function changePassword() {
  passwordMessage.value = ''
  passwordError.value = ''

  if (!passwordForm.oldPassword) {
    passwordError.value = '请输入当前密码'
    return
  }
  if (passwordForm.newPassword.length < 6) {
    passwordError.value = '新密码至少需要 6 个字符'
    return
  }
  if (passwordForm.newPassword !== passwordForm.confirmPassword) {
    passwordError.value = '两次输入的新密码不一致'
    return
  }

  savingPassword.value = true
  try {
    await changePasswordRequest({
      oldPassword: passwordForm.oldPassword,
      newPassword: passwordForm.newPassword,
    })
    passwordForm.oldPassword = ''
    passwordForm.newPassword = ''
    passwordForm.confirmPassword = ''
    passwordMessage.value = '密码已更新'
    await auth.logout()
  } catch (error) {
    passwordError.value =
      error instanceof ApiError ? error.message : '修改失败，请稍后重试'
  } finally {
    savingPassword.value = false
  }
}

async function logout() {
  loggingOut.value = true
  try {
    await auth.logout()
    await router.replace('/login')
  } finally {
    loggingOut.value = false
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
        <div class="flex items-center gap-2">
          <span class="grid size-8 place-items-center rounded-xl bg-blue-600 text-white">
            <MessageCircleHeart :size="16" />
          </span>
          <span class="text-sm font-semibold text-stone-800">小记</span>
        </div>
        <span class="text-stone-300">/</span>
        <span class="text-xs text-stone-500">个人中心</span>
        <RouterLink to="/" class="ml-auto text-xs text-blue-600 hover:text-blue-700">
          返回聊天
        </RouterLink>
      </div>
    </header>

    <main class="mx-auto max-w-5xl px-4 py-8 sm:px-6 sm:py-10">
      <div class="mb-7">
        <h1 class="text-2xl font-semibold tracking-tight text-stone-800">个人中心</h1>
        <p class="mt-1.5 text-xs text-stone-400">管理你的昵称、密码和登录状态。</p>
      </div>

      <div v-if="user" class="grid gap-5 lg:grid-cols-[280px_1fr]">
        <aside class="space-y-4">
          <section class="rounded-2xl border border-stone-200 bg-white p-5 shadow-sm shadow-stone-900/[0.03]">
            <div class="flex flex-col items-center text-center">
              <div class="grid size-20 place-items-center rounded-3xl bg-blue-50 text-2xl font-semibold text-blue-600">
                {{ avatarInitial }}
              </div>
              <h2 class="mt-4 text-base font-semibold text-stone-800">{{ user.displayName }}</h2>
              <p class="mt-1 text-xs text-stone-400">Hark 用户</p>
            </div>

            <div class="mt-6 space-y-3 border-t border-stone-100 pt-5 text-[11px] text-stone-500">
              <div class="flex items-center gap-2">
                <Mail :size="14" class="text-stone-300" />
                <span class="min-w-0 truncate">{{ user.email }}</span>
              </div>
              <div class="flex items-center gap-2">
                <CalendarDays :size="14" class="text-stone-300" />
                <span>{{ joinedAt }} 加入</span>
              </div>
              <div class="flex items-center gap-2">
                <ShieldCheck :size="14" class="text-emerald-400" />
                <span>{{ user.isActive ? '账号状态正常' : '账号已停用' }}</span>
              </div>
            </div>
          </section>

          <button
            type="button"
            :disabled="loggingOut"
            class="flex w-full items-center justify-center gap-2 rounded-xl border border-stone-200 bg-white px-4 py-2.5 text-xs text-stone-500 transition hover:border-red-200 hover:bg-red-50 hover:text-red-600 disabled:opacity-60"
            @click="logout"
          >
            <LoaderCircle v-if="loggingOut" :size="14" class="animate-spin" />
            <LogOut v-else :size="14" />
            退出登录
          </button>
        </aside>

        <div class="space-y-5">
          <section class="rounded-2xl border border-stone-200 bg-white p-5 shadow-sm shadow-stone-900/[0.03] sm:p-6">
            <div class="flex items-start gap-3">
              <span class="grid size-9 shrink-0 place-items-center rounded-xl bg-stone-100 text-stone-500">
                <UserRound :size="17" />
              </span>
              <div>
                <h2 class="text-sm font-semibold text-stone-800">基本信息</h2>
                <p class="mt-1 text-[11px] text-stone-400">昵称会显示在侧栏和个人中心。</p>
              </div>
            </div>

            <div class="mt-6 grid gap-4 sm:grid-cols-2">
              <label class="field-label">
                昵称
                <input
                  v-model="displayName"
                  type="text"
                  maxlength="50"
                  class="field-input"
                  placeholder="你的昵称"
                />
              </label>
              <label class="field-label">
                邮箱
                <input :value="user.email" type="email" disabled class="field-input bg-stone-50 text-stone-400" />
              </label>
              <label class="field-label sm:col-span-2">
                手机号
                <span class="relative mt-1.5 block">
                  <Smartphone :size="14" class="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-stone-300" />
                  <input
                    v-model="phone"
                    type="tel"
                    maxlength="13"
                    autocomplete="tel"
                    class="field-input !mt-0 !pl-9"
                    placeholder="未绑定，留空保存可解绑"
                  />
                </span>
                <span class="mt-1 block text-[10px] font-normal text-stone-400">
                  当前版本直接保存手机号，不做短信验证。
                </span>
              </label>
            </div>

            <p v-if="profileError" class="mt-4 rounded-lg bg-red-50 px-3 py-2 text-[11px] text-red-600">
              {{ profileError }}
            </p>
            <p v-if="profileMessage" class="mt-4 flex items-center gap-1.5 rounded-lg bg-emerald-50 px-3 py-2 text-[11px] text-emerald-600">
              <CheckCircle2 :size="13" />
              {{ profileMessage }}
            </p>

            <div class="mt-5 flex justify-end">
              <button
                type="button"
                :disabled="savingProfile"
                class="button-primary flex items-center gap-1.5 disabled:cursor-wait disabled:opacity-60"
                @click="saveProfile"
              >
                <LoaderCircle v-if="savingProfile" :size="14" class="animate-spin" />
                <Save v-else :size="14" />
                保存修改
              </button>
            </div>
          </section>

          <section class="rounded-2xl border border-stone-200 bg-white p-5 shadow-sm shadow-stone-900/[0.03] sm:p-6">
            <div class="flex items-start gap-3">
              <span class="grid size-9 shrink-0 place-items-center rounded-xl bg-amber-50 text-amber-600">
                <KeyRound :size="17" />
              </span>
              <div>
                <h2 class="text-sm font-semibold text-stone-800">修改密码</h2>
                <p class="mt-1 text-[11px] text-stone-400">修改后建议重新登录一次。</p>
              </div>
            </div>

            <div class="mt-6 grid gap-4 sm:grid-cols-2">
              <label class="field-label sm:col-span-2">
                当前密码
                <input
                  v-model="passwordForm.oldPassword"
                  type="password"
                  autocomplete="current-password"
                  class="field-input"
                  placeholder="输入当前密码"
                />
              </label>
              <label class="field-label">
                新密码
                <input
                  v-model="passwordForm.newPassword"
                  type="password"
                  autocomplete="new-password"
                  class="field-input"
                  placeholder="至少 6 个字符"
                />
              </label>
              <label class="field-label">
                确认新密码
                <input
                  v-model="passwordForm.confirmPassword"
                  type="password"
                  autocomplete="new-password"
                  class="field-input"
                  placeholder="再输入一次"
                />
              </label>
            </div>

            <p v-if="passwordError" class="mt-4 rounded-lg bg-red-50 px-3 py-2 text-[11px] text-red-600">
              {{ passwordError }}
            </p>
            <p v-if="passwordMessage" class="mt-4 flex items-center gap-1.5 rounded-lg bg-emerald-50 px-3 py-2 text-[11px] text-emerald-600">
              <CheckCircle2 :size="13" />
              {{ passwordMessage }}
            </p>

            <div class="mt-5 flex justify-end">
              <button
                type="button"
                :disabled="savingPassword"
                class="button-secondary flex items-center gap-1.5 disabled:cursor-wait disabled:opacity-60"
                @click="changePassword"
              >
                <LoaderCircle v-if="savingPassword" :size="14" class="animate-spin" />
                <KeyRound v-else :size="14" />
                更新密码
              </button>
            </div>
          </section>
        </div>
      </div>

      <div v-else class="rounded-2xl border border-stone-200 bg-white p-10 text-center text-sm text-stone-400">
        正在读取用户信息…
      </div>
    </main>

  </div>
</template>
