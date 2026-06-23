import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import axios from 'axios'

const TOKEN_KEY = 'autopatch_token'

export const useAuthStore = defineStore('auth', () => {
  const token = ref(localStorage.getItem(TOKEN_KEY) ?? '')
  const user  = ref(null)   // { id, username, role }

  // Initialize global axios header on store creation (page reload)
  if (token.value) {
    axios.defaults.headers.common['Authorization'] = `Bearer ${token.value}`
  }

  const isLoggedIn = computed(() => !!token.value)
  const isAdmin    = computed(() => user.value?.role === 'admin')
  const isViewer   = computed(() => user.value?.role === 'viewer')
  const isUser     = computed(() => user.value?.role === 'user')

  function _setToken(t) {
    token.value = t
    localStorage.setItem(TOKEN_KEY, t)
    axios.defaults.headers.common['Authorization'] = `Bearer ${t}`
  }

  async function login(username, password) {
    const { data } = await axios.post('/api/auth/login', { username, password })
    _setToken(data.access_token)
    await fetchMe()
  }

  async function fetchMe() {
    if (!token.value) return
    axios.defaults.headers.common['Authorization'] = `Bearer ${token.value}`
    const { data } = await axios.get('/api/auth/me')
    user.value = data
  }

  function logout() {
    token.value = ''
    user.value  = null
    localStorage.removeItem(TOKEN_KEY)
    delete axios.defaults.headers.common['Authorization']
  }

  return { token, user, isLoggedIn, isAdmin, isViewer, isUser, login, fetchMe, logout }
})
