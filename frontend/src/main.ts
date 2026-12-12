import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import router from './router'
import { persistChatState, useChatStore } from './stores/chatStore'
import { useAuthStore } from './stores/authStore'
import { UNAUTHORIZED_EVENT } from './services/token'
import './index.css'

const app = createApp(App)
const pinia = createPinia()

app.use(pinia)
app.use(router)

const chatStore = useChatStore(pinia)
chatStore.$subscribe(
  (_mutation, state) => {
    persistChatState(state)
  },
  { detached: true },
)

const authStore = useAuthStore(pinia)
window.addEventListener(UNAUTHORIZED_EVENT, () => {
  const current = router.currentRoute.value
  authStore.clearSession()

  if (current.name && current.name !== 'login') {
    void router.replace({
      name: 'login',
      query: { redirect: current.fullPath },
    })
  }
})

app.mount('#app')
