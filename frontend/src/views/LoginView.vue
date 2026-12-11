<template>
  <div class="min-h-screen flex items-center justify-center bg-[#e8edf3] dark:bg-slate-900 px-4 transition-colors">
    <div class="w-full max-w-[360px]">

      <!-- Login Card -->
      <div class="bg-[#f1f5f9] dark:bg-slate-800 rounded-[10px] border border-slate-300 dark:border-slate-700 shadow-lg px-8 pt-9 pb-7">
        <!-- Logo / Title -->
        <img src="/images/ap_logo.svg" alt="AutoPatch" class="h-14 w-auto mb-5 rounded" />
        <h1 class="text-xl font-bold text-ks-700 dark:text-slate-100">AutoPatch Manager</h1>
        <p class="text-slate-500 dark:text-slate-400 text-[13px] mt-0.5 mb-7">Anmeldung erforderlich</p>

        <form @submit.prevent="submit" class="space-y-4">
          <div>
            <label class="label">Benutzername</label>
            <input
              v-model="form.username"
              class="input"
              placeholder="admin"
              autocomplete="username"
              required
            />
          </div>
          <div>
            <label class="label">Passwort</label>
            <input
              v-model="form.password"
              type="password"
              class="input"
              autocomplete="current-password"
              required
            />
          </div>
          <div v-if="error"
            class="text-red-600 dark:text-red-400 text-sm bg-red-50 dark:bg-red-950/50 border border-red-200 dark:border-red-800 rounded-lg px-3 py-2">
            {{ error }}
          </div>
          <button type="submit" class="btn-primary w-full mt-2 py-2.5" :disabled="loading">
            <span v-if="loading" class="flex items-center justify-center gap-2">
              <svg class="w-4 h-4 animate-spin" fill="none" viewBox="0 0 24 24">
                <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"/>
                <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z"/>
              </svg>
              Anmeldung…
            </span>
            <span v-else>Anmelden</span>
          </button>
        </form>
      </div>

      <p class="text-center text-slate-400 dark:text-slate-500 text-xs mt-6">
        AutoPatch Manager
      </p>
    </div>
  </div>
</template>

<script setup>
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth.js'

const auth   = useAuthStore()
const router = useRouter()
const form   = reactive({ username: '', password: '' })
const error  = ref('')
const loading = ref(false)

async function submit() {
  error.value   = ''
  loading.value = true
  try {
    await auth.login(form.username, form.password)
    router.push('/')
  } catch (e) {
    error.value = e.response?.data?.detail ?? 'Anmeldung fehlgeschlagen'
  } finally {
    loading.value = false
  }
}
</script>
