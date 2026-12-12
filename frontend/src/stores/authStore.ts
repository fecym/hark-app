import { defineStore } from 'pinia'
import { authApi } from '../services/auth'
import {
  clearAccessToken,
  getAccessToken,
  setAccessToken,
} from '../services/token'
import type {
  AuthUser,
  ChangePasswordInput,
  LoginInput,
  ProfileUpdateInput,
  RegisterInput,
} from '../types/auth'

interface AuthState {
  user: AuthUser | null
  initialized: boolean
  loading: boolean
}

export const useAuthStore = defineStore('auth', {
  state: (): AuthState => ({
    user: null,
    initialized: false,
    loading: false,
  }),

  getters: {
    isAuthenticated: (state) => Boolean(state.user),
  },

  actions: {
    async bootstrap() {
      if (this.initialized || this.loading) return
      if (!getAccessToken()) {
        this.user = null
        this.initialized = true
        return
      }

      this.loading = true
      try {
        await this.getUser()
      } catch {
        clearAccessToken()
        this.user = null
      } finally {
        this.initialized = true
        this.loading = false
      }
    },

    async getUser() {
      this.loading = true
      try {
        this.user = await authApi.me()
      } catch (e) {
        clearAccessToken()
        this.user = null
      } finally {
        this.loading = false
      }
    },

    async login(payload: LoginInput) {
      this.loading = true
      try {
        const session = await authApi.login(payload)
        setAccessToken(session.accessToken)
        this.user = session.user
        this.initialized = true
        return this.user
      } finally {
        this.loading = false
      }
    },

    async register(payload: RegisterInput) {
      this.loading = true
      try {
        const session = await authApi.register(payload)
        setAccessToken(session.accessToken)
        this.user = session.user
        this.initialized = true
        return this.user
      } finally {
        this.loading = false
      }
    },

    async logout() {
      this.loading = true
      try {
        if (getAccessToken()) await authApi.logout()
      } catch {
        // 退出接口失败时，仍然清空前端登录态，避免界面卡死。
      } finally {
        clearAccessToken()
        this.user = null
        this.initialized = true
        this.loading = false
        location.href = '/login'
      }
    },

    clearSession() {
      clearAccessToken()
      this.user = null
      this.initialized = true
      this.loading = false
    },

    async updateProfile(payload: ProfileUpdateInput, id: string) {
      const updateRes = await authApi.updateProfile(payload, id)
      if (!updateRes) return
      await this.getUser()
    },

    async changePassword(payload: ChangePasswordInput) {
      await authApi.changePassword(payload)
    },
  },
})
