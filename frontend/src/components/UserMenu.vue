<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink, useRouter } from 'vue-router'
import { ChevronRight, LoaderCircle, LogIn, LogOut, Settings, UserRound, UserPlus } from '@lucide/vue'
import { useAuthStore } from '../stores/authStore'

const router = useRouter()
const auth = useAuthStore()
const loggingOut = ref(false)

onMounted(() => {
  void auth.bootstrap()
})

const initial = computed(() => {
  const name = auth.user?.displayName || auth.user?.email || '小'
  return Array.from(name)[0] ?? '小'
})

async function logout() {
  loggingOut.value = true
  try {
    await auth.logout()
    await router.push('/login')
  } finally {
    loggingOut.value = false
  }
}
</script>

<template>
  <div>
    <div
      v-if="auth.user"
      class="flex items-center gap-1 rounded-xl border border-stone-200 bg-white p-2.5 transition hover:border-blue-200"
    >
      <RouterLink to="/profile" class="group flex min-w-0 flex-1 items-center gap-2.5">
        <span class="grid size-8 shrink-0 place-items-center rounded-xl bg-blue-50 text-xs font-semibold text-blue-600">
          {{ initial }}
        </span>
        <span class="min-w-0 flex-1">
          <span class="block truncate text-[11px] font-medium text-stone-700">
            {{ auth.user.displayName }}
          </span>
          <span class="mt-0.5 block truncate text-[9px] text-stone-400">
            {{ auth.user.email }}
          </span>
        </span>
        <ChevronRight :size="13" class="text-stone-300 group-hover:text-blue-400" />
      </RouterLink>
      <RouterLink
        to="/settings"
        class="grid size-7 shrink-0 place-items-center rounded-lg text-stone-400 transition hover:bg-stone-100 hover:text-stone-600"
        aria-label="打开配置中心"
        title="配置中心"
      >
        <Settings :size="14" />
      </RouterLink>
      <button
        type="button"
        class="grid size-7 shrink-0 place-items-center rounded-lg text-stone-300 transition hover:bg-red-50 hover:text-red-500"
        aria-label="退出登录"
        :disabled="loggingOut"
        @click="logout"
      >
        <LoaderCircle v-if="loggingOut" :size="13" class="animate-spin" />
        <LogOut v-else :size="13" />
      </button>
    </div>

    <div v-else class="rounded-xl border border-stone-200 bg-stone-50/70 p-2.5">
      <div class="flex items-center gap-2">
        <span class="grid size-7 place-items-center rounded-lg bg-white text-stone-400 shadow-sm">
          <UserRound :size="14" />
        </span>
        <div class="min-w-0 flex-1">
          <p class="text-[11px] font-medium text-stone-600">还没有登录</p>
          <p class="mt-0.5 text-[9px] text-stone-400">登录后同步你的对话</p>
        </div>
      </div>
      <div class="mt-2 grid grid-cols-2 gap-1.5">
        <RouterLink
          to="/login"
          class="flex items-center justify-center gap-1 rounded-lg border border-stone-200 bg-white px-2 py-1.5 text-[10px] text-stone-500 transition hover:border-blue-200 hover:text-blue-600"
        >
          <LogIn :size="11" />
          登录
        </RouterLink>
        <RouterLink
          to="/register"
          class="flex items-center justify-center gap-1 rounded-lg bg-blue-600 px-2 py-1.5 text-[10px] text-white transition hover:bg-blue-700"
        >
          <UserPlus :size="11" />
          注册
        </RouterLink>
      </div>
    </div>
  </div>
</template>
