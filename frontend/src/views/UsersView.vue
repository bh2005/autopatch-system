<template>
  <div>
    <div class="flex items-center justify-between mb-5">
      <h1 class="text-xl font-bold">Benutzerverwaltung</h1>
      <button class="btn-primary" @click="openCreate">+ Benutzer anlegen</button>
    </div>

    <div class="bg-white dark:bg-slate-800 rounded-xl ring-1 ring-gray-200 dark:ring-slate-700 overflow-x-auto">
      <table class="w-full text-left">
        <thead>
          <tr class="text-xs text-gray-400 dark:text-slate-500 uppercase border-b border-gray-100 dark:border-slate-700">
            <th class="py-2.5 px-4">Benutzer</th>
            <th class="py-2.5 px-4">Rolle</th>
            <th class="py-2.5 px-4">Quelle</th>
            <th class="py-2.5 px-4">Status</th>
            <th class="py-2.5 px-4">Hosts</th>
            <th class="py-2.5 px-4">Aktionen</th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="u in users"
            :key="u.id"
            class="border-t border-gray-100 dark:border-slate-700 hover:bg-gray-50 dark:hover:bg-slate-700/40 transition-colors"
          >
            <td class="py-2.5 px-4">
              <div class="font-medium text-gray-800 dark:text-slate-100">{{ u.username }}</div>
              <div class="text-xs text-gray-400 dark:text-slate-500">{{ u.full_name }}</div>
            </td>
            <td class="py-2.5 px-4">
              <span class="badge" :class="roleBadge(u.role)">{{ u.role }}</span>
            </td>
            <td class="py-2.5 px-4">
              <span
                class="badge"
                :class="u.auth_source === 'ldap'
                  ? 'bg-indigo-100 text-indigo-700 dark:bg-indigo-900/40 dark:text-indigo-300'
                  : 'bg-gray-100 text-gray-500 dark:bg-slate-700 dark:text-slate-400'"
                :title="u.auth_source === 'ldap' ? 'LDAP / Active Directory' : 'Lokaler Account'"
              >
                {{ u.auth_source === 'ldap' ? 'LDAP' : 'lokal' }}
              </span>
            </td>
            <td class="py-2.5 px-4">
              <span class="badge" :class="u.enabled
                ? 'bg-green-100 text-green-700 dark:bg-green-900/40 dark:text-green-300'
                : 'bg-gray-100 text-gray-500 dark:bg-slate-700 dark:text-slate-400'">
                {{ u.enabled ? 'aktiv' : 'deaktiviert' }}
              </span>
            </td>
            <td class="py-2.5 px-4 text-sm text-gray-500 dark:text-slate-400">
              <span v-if="u.role === 'user'">
                {{ u.host_ids?.length ?? 0 }} Host(s)
                <button class="ml-1 text-ks-500 hover:underline text-xs" @click="openHosts(u)">
                  Bearbeiten
                </button>
              </span>
              <span v-else class="text-gray-400 dark:text-slate-500">alle</span>
            </td>
            <td class="py-2.5 px-4">
              <div class="flex gap-1">
                <button class="btn-ghost text-xs py-1 px-2" @click="openEdit(u)">Edit</button>
                <button
                  v-if="u.id !== auth.user?.id"
                  class="btn-danger text-xs py-1 px-2"
                  @click="remove(u)"
                >Del</button>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
      <div v-if="!users.length" class="text-gray-400 dark:text-slate-500 text-sm p-6 text-center">
        Keine Benutzer vorhanden.
      </div>
    </div>

    <!-- Create/Edit User Modal -->
    <div v-if="modal.open" class="fixed inset-0 bg-gray-900/60 flex items-center justify-center z-50 px-4">
      <div class="bg-white dark:bg-slate-800 rounded-2xl shadow-2xl ring-1 ring-gray-200 dark:ring-slate-700 p-6 w-full max-w-md">
        <h2 class="text-lg font-bold text-ks-600 dark:text-ks-300 mb-4">{{ modal.id ? 'Benutzer bearbeiten' : 'Neuer Benutzer' }}</h2>
        <div class="space-y-3">
          <div>
            <label class="label">Benutzername</label>
            <input v-model="form.username" class="input" :disabled="!!modal.id" />
          </div>
          <div>
            <label class="label">Vollständiger Name</label>
            <input v-model="form.full_name" class="input" />
          </div>
          <div>
            <label class="label">Rolle</label>
            <select v-model="form.role" class="input">
              <option value="admin">Admin — voller Zugriff</option>
              <option value="user">User — nur eigene Hosts</option>
              <option value="viewer">Viewer — nur lesen</option>
            </select>
          </div>
          <div>
            <label class="label">Passwort {{ modal.id ? '(leer lassen = nicht ändern)' : '' }}</label>
            <input v-model="form.password" type="password" class="input" />
          </div>
          <div class="flex items-center gap-2">
            <input type="checkbox" v-model="form.enabled" :true-value="1" :false-value="0" id="enabled" />
            <label for="enabled" class="text-sm text-gray-700 dark:text-gray-300">Account aktiv</label>
          </div>
        </div>
        <div class="flex gap-3 mt-5 justify-end">
          <button class="btn-ghost" @click="modal.open = false">Abbrechen</button>
          <button class="btn-primary" @click="save">Speichern</button>
        </div>
      </div>
    </div>

    <!-- Host Permissions Modal -->
    <div v-if="hostModal.open" class="fixed inset-0 bg-gray-900/60 flex items-center justify-center z-50 px-4">
      <div class="bg-white dark:bg-slate-800 rounded-2xl shadow-2xl ring-1 ring-gray-200 dark:ring-slate-700 p-6 w-full max-w-md">
        <h2 class="text-lg font-bold text-ks-600 dark:text-ks-300 mb-1">Host-Berechtigungen</h2>
        <p class="text-sm text-gray-500 dark:text-slate-400 mb-4">{{ hostModal.username }}</p>
        <div class="space-y-1 max-h-72 overflow-y-auto border border-gray-200 dark:border-slate-700 rounded-lg p-2 bg-gray-50 dark:bg-slate-900/40">
          <label
            v-for="h in allHosts"
            :key="h.id"
            class="flex items-center gap-2 cursor-pointer hover:bg-gray-100 dark:hover:bg-slate-700/50 px-2 py-1 rounded"
          >
            <input type="checkbox" :value="h.id" v-model="hostModal.selected" class="accent-ks-600" />
            <span class="text-sm text-gray-700 dark:text-slate-200">{{ h.hostname }}</span>
            <span class="badge ml-auto" :class="osBadge(h.os_type)">{{ h.os_type }}</span>
          </label>
          <div v-if="!allHosts.length" class="text-gray-400 dark:text-slate-500 text-sm px-2 py-1">Keine Hosts vorhanden.</div>
        </div>
        <div class="flex gap-3 mt-5 justify-end">
          <button class="btn-ghost" @click="hostModal.open = false">Abbrechen</button>
          <button class="btn-primary" @click="saveHosts">Speichern</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { useAuthStore } from '../stores/auth.js'
import { hostsApi, usersApi } from '../api/index.js'

const auth     = useAuthStore()
const users    = ref([])
const allHosts = ref([])
const modal    = reactive({ open: false, id: null })
const form     = reactive({ username: '', full_name: '', role: 'viewer', password: '', enabled: 1 })
const hostModal = reactive({ open: false, userId: null, username: '', selected: [] })

function roleBadge(role) {
  return {
    admin:  'bg-purple-100 text-purple-700 dark:bg-purple-900/40 dark:text-purple-300',
    user:   'bg-ks-100 text-ks-700 dark:bg-ks-900/40 dark:text-ks-300',
    viewer: 'bg-gray-100 text-gray-600 dark:bg-slate-700 dark:text-slate-300',
  }[role] ?? 'bg-gray-100 text-gray-600 dark:bg-slate-700 dark:text-slate-300'
}

function osBadge(os) {
  return {
    debian:  'bg-blue-100 text-blue-700 dark:bg-blue-900/40 dark:text-blue-300',
    ubuntu:  'bg-orange-100 text-orange-700 dark:bg-orange-900/40 dark:text-orange-300',
    suse:    'bg-green-100 text-green-700 dark:bg-green-900/40 dark:text-green-300',
  }[os] ?? 'bg-gray-100 text-gray-600 dark:bg-slate-700 dark:text-slate-300'
}

function openCreate() {
  Object.assign(form, { username: '', full_name: '', role: 'viewer', password: '', enabled: 1 })
  modal.id = null
  modal.open = true
}

function openEdit(u) {
  Object.assign(form, { username: u.username, full_name: u.full_name ?? '', role: u.role, password: '', enabled: u.enabled })
  modal.id = u.id
  modal.open = true
}

async function save() {
  const payload = { ...form }
  if (!payload.password) delete payload.password
  if (modal.id) await usersApi.update(modal.id, payload)
  else           await usersApi.create(payload)
  modal.open = false
  await load()
}

async function remove(u) {
  if (confirm(`Benutzer "${u.username}" löschen?`)) {
    await usersApi.remove(u.id)
    await load()
  }
}

function openHosts(u) {
  hostModal.userId   = u.id
  hostModal.username = u.username
  hostModal.selected = [...(u.host_ids ?? [])]
  hostModal.open     = true
}

async function saveHosts() {
  await usersApi.setHosts(hostModal.userId, hostModal.selected)
  hostModal.open = false
  await load()
}

async function load() {
  const { data } = await usersApi.list()
  users.value = data
}

onMounted(async () => {
  await load()
  const { data } = await hostsApi.list()
  allHosts.value = data
})
</script>
