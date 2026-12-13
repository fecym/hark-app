import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import router from './router'
import { useAuthStore } from './stores/authStore'
import { useChatStore } from './stores/chatStore'
import { UNAUTHORIZED_EVENT } from './services/token'
import './index.css'

const app = createApp(App)
const pinia = createPinia()

app.use(pinia)
app.use(router)

try {
  // 旧版演示会话不再作为真实数据源，清理一次遗留缓存。
  localStorage.removeItem('harkChatStore')
} catch {
  // 浏览器可能禁用 localStorage，不影响应用启动。
}

const authStore = useAuthStore(pinia)
const chatStore = useChatStore(pinia)
window.addEventListener(UNAUTHORIZED_EVENT, () => {
  const current = router.currentRoute.value
  authStore.clearSession()
  chatStore.clearCurrent()
  chatStore.conversations = []

  if (current.name && current.name !== 'login') {
    void router.replace({
      name: 'login',
      query: { redirect: current.fullPath },
    })
  }
})

app.mount('#app')
