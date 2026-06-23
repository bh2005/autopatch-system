<template>
  <div>
    <div class="flex items-center justify-between mb-5">
      <h1 class="text-xl font-bold">Benachrichtigungen</h1>
      <button class="btn-primary" @click="openCreate">+ Neu</button>
    </div>

    <div v-if="!notifications.length" class="bg-white dark:bg-slate-800 rounded-xl ring-1 ring-gray-200 dark:ring-slate-700 p-8 text-center text-gray-400 dark:text-slate-500 text-sm">
      Noch keine Benachrichtigungen konfiguriert.
    </div>

    <div class="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4 mb-4">
      <div
        v-for="n in notifications" :key="n.id"
        class="bg-white dark:bg-slate-800 rounded-xl ring-1 ring-gray-200 dark:ring-slate-700 p-4 flex flex-col gap-3"
      >
        <div class="flex items-start justify-between">
          <div class="min-w-0">
            <div class="font-semibold text-gray-800 dark:text-slate-100">{{ n.name }}</div>
            <div class="text-xs text-gray-400 dark:text-slate-500 mt-0.5 break-all">{{ n.target }}</div>
          </div>
          <div class="flex gap-1 ml-2 flex-shrink-0">
            <span class="badge" :class="n.type === 'email'
              ? 'bg-blue-100 text-blue-700 dark:bg-blue-900/40 dark:text-blue-300'
              : 'bg-purple-100 text-purple-700 dark:bg-purple-900/40 dark:text-purple-300'">
              {{ n.type }}
            </span>
            <span class="badge" :class="n.enabled
              ? 'bg-green-100 text-green-700 dark:bg-green-900/40 dark:text-green-300'
              : 'bg-gray-100 text-gray-500 dark:bg-slate-700 dark:text-slate-400'">
              {{ n.enabled ? 'aktiv' : 'aus' }}
            </span>
          </div>
        </div>

        <div class="flex gap-3 text-xs text-gray-400 dark:text-slate-500">
          <span :class="n.on_failure ? 'text-red-600 dark:text-red-400 font-medium' : ''">
            {{ n.on_failure ? '✓' : '○' }} Bei Fehler
          </span>
          <span :class="n.on_success ? 'text-green-600 dark:text-green-400 font-medium' : ''">
            {{ n.on_success ? '✓' : '○' }} Bei Erfolg
          </span>
          <span :class="n.on_always ? 'text-gray-700 dark:text-gray-300 font-medium' : ''">
            {{ n.on_always ? '✓' : '○' }} Immer
          </span>
        </div>

        <div class="flex gap-2 mt-auto pt-2 border-t border-gray-100 dark:border-slate-700">
          <button class="btn-ghost text-xs py-1 px-2 flex-1" @click="openEdit(n)">Edit</button>
          <button class="btn-ghost text-xs py-1 px-2 flex-1" @click="sendTest(n)" :disabled="testing === n.id">
            {{ testing === n.id ? 'Sende…' : 'Test' }}
          </button>
          <button class="btn-danger text-xs py-1 px-2" @click="remove(n)">Del</button>
        </div>
      </div>
    </div>

    <div
      v-if="testResult"
      class="rounded-xl ring-1 px-4 py-3 text-sm mt-2"
      :class="testResult.ok
        ? 'bg-green-50 dark:bg-green-900/20 ring-green-300 dark:ring-green-700'
        : 'bg-red-50 dark:bg-red-900/20 ring-red-300 dark:ring-red-700'"
    >
      <span :class="testResult.ok ? 'text-green-700 dark:text-green-300' : 'text-red-700 dark:text-red-300'">
        {{ testResult.ok ? '✓ Test erfolgreich gesendet' : '✗ Test fehlgeschlagen' }}
      </span>
    </div>

    <!-- Modal -->
    <div v-if="modal.open" class="fixed inset-0 bg-gray-900/60 flex items-center justify-center z-50 px-4">
      <div class="bg-white dark:bg-slate-800 rounded-2xl shadow-2xl ring-1 ring-gray-200 dark:ring-slate-700 p-6 w-full max-w-md">
        <h2 class="text-lg font-bold text-ks-600 dark:text-ks-300 mb-4">
          {{ modal.id ? 'Benachrichtigung bearbeiten' : 'Neue Benachrichtigung' }}
        </h2>
        <div class="space-y-3">
          <div>
            <label class="label">Name</label>
            <input v-model="form.name" class="input" placeholder="Admin E-Mail" />
          </div>
          <div>
            <label class="label">Typ</label>
            <select v-model="form.type" class="input">
              <option value="email">E-Mail</option>
              <option value="webhook">Webhook (Teams / Slack / …)</option>
            </select>
          </div>
          <div>
            <label class="label">{{ form.type === 'email' ? 'E-Mail-Adresse' : 'Webhook-URL' }}</label>
            <input
              v-model="form.target"
              class="input"
              :placeholder="form.type === 'email' ? 'ops@example.com' : 'https://hooks.teams.microsoft.com/…'"
            />
          </div>
          <div class="space-y-2 pt-1">
            <label class="label">Auslöser</label>
            <label class="flex items-center gap-2 cursor-pointer">
              <input type="checkbox" v-model="form.on_failure" :true-value="1" :false-value="0" />
              <span class="text-sm text-red-600 dark:text-red-400">Bei Fehler (empfohlen)</span>
            </label>
            <label class="flex items-center gap-2 cursor-pointer">
              <input type="checkbox" v-model="form.on_success" :true-value="1" :false-value="0" />
              <span class="text-sm text-green-600 dark:text-green-400">Bei Erfolg</span>
            </label>
            <label class="flex items-center gap-2 cursor-pointer">
              <input type="checkbox" v-model="form.on_always" :true-value="1" :false-value="0" />
              <span class="text-sm text-gray-700 dark:text-gray-300">Immer</span>
            </label>
          </div>
          <div class="flex items-center gap-2">
            <input type="checkbox" v-model="form.enabled" :true-value="1" :false-value="0" id="notif-enabled" />
            <label for="notif-enabled" class="text-sm text-gray-700 dark:text-gray-300">Aktiv</label>
          </div>
        </div>
        <div class="flex gap-3 mt-5 justify-end">
          <button class="btn-ghost" @click="modal.open = false">Abbrechen</button>
          <button class="btn-primary" @click="save">Speichern</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { notificationsApi } from '../api/index.js'

const notifications = ref([])
const testing    = ref(null)
const testResult = ref(null)
const modal = reactive({ open: false, id: null })
const form  = reactive({ name: '', type: 'email', target: '', on_failure: 1, on_success: 0, on_always: 0, enabled: 1 })

function openCreate() {
  Object.assign(form, { name: '', type: 'email', target: '', on_failure: 1, on_success: 0, on_always: 0, enabled: 1 })
  modal.id = null; modal.open = true
}

function openEdit(n) {
  Object.assign(form, { ...n })
  modal.id = n.id; modal.open = true
}

async function save() {
  if (modal.id) await notificationsApi.update(modal.id, form)
  else           await notificationsApi.create(form)
  modal.open = false
  await load()
}

async function remove(n) {
  if (confirm(`"${n.name}" löschen?`)) {
    await notificationsApi.remove(n.id)
    await load()
  }
}

async function sendTest(n) {
  testing.value    = n.id
  testResult.value = null
  try {
    await notificationsApi.test(n.id)
    testResult.value = { ok: true }
  } catch {
    testResult.value = { ok: false }
  } finally {
    testing.value = null
    setTimeout(() => { testResult.value = null }, 5000)
  }
}

async function load() {
  const { data } = await notificationsApi.list()
  notifications.value = data
}

onMounted(load)
</script>
