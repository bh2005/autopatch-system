<template>
  <div>
    <div class="flex items-center justify-between mb-5">
      <h1 class="text-xl font-bold">Audit-Log</h1>
      <div class="flex gap-2">
        <button class="btn-ghost text-sm" @click="downloadCSV" title="Aktuelle Ansicht als CSV">↓ CSV</button>
        <button class="btn-ghost text-sm" @click="downloadJSON" title="Aktuelle Ansicht als JSON">↓ JSON</button>
        <button class="btn-ghost text-sm" @click="load">Aktualisieren</button>
      </div>
    </div>

    <!-- Filter -->
    <div class="flex flex-wrap gap-2 mb-4">
      <select v-model="filter.action" @change="load" class="input w-auto text-sm">
        <option value="">Alle Aktionen</option>
        <option v-for="a in actions" :key="a" :value="a">{{ a }}</option>
      </select>
      <input
        v-model="filter.user"
        @input="debounceLoad"
        class="input w-48 text-sm"
        placeholder="Benutzer filtern…"
      />
    </div>

    <div class="bg-white dark:bg-slate-800 rounded-xl ring-1 ring-gray-200 dark:ring-slate-700 overflow-x-auto">
      <table class="w-full text-left text-sm">
        <thead>
          <tr class="text-xs text-gray-400 dark:text-slate-500 uppercase border-b border-gray-100 dark:border-slate-700">
            <th class="py-2.5 px-4">Zeit</th>
            <th class="py-2.5 px-4">Benutzer</th>
            <th class="py-2.5 px-4">Aktion</th>
            <th class="py-2.5 px-4">Ressource</th>
            <th class="py-2.5 px-4">Detail</th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="e in entries"
            :key="e.id"
            class="border-t border-gray-100 dark:border-slate-700"
            :class="rowClass(e.action)"
          >
            <td class="py-1.5 px-4 text-xs text-gray-400 dark:text-slate-500 whitespace-nowrap">
              {{ fmtDate(e.ts) }}
            </td>
            <td class="py-1.5 px-4 font-medium text-gray-800 dark:text-slate-100">{{ e.username }}</td>
            <td class="py-1.5 px-4">
              <span class="badge" :class="actionBadge(e.action)">{{ e.action }}</span>
            </td>
            <td class="py-1.5 px-4 text-gray-500 dark:text-slate-400 text-xs">
              <span v-if="e.resource_type">{{ e.resource_type }}</span>
              <span v-if="e.resource_id" class="ml-1 text-gray-400 dark:text-slate-500">/ {{ e.resource_id }}</span>
            </td>
            <td class="py-1.5 px-4 text-xs text-gray-400 dark:text-slate-500 max-w-xs truncate">{{ e.detail }}</td>
          </tr>
        </tbody>
      </table>
      <div v-if="!entries.length" class="text-gray-400 dark:text-slate-500 text-sm p-6 text-center">Keine Einträge.</div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { auditLogApi } from '../api/index.js'

const entries = ref([])
const actions = ref([])
const filter  = reactive({ action: '', user: '' })
let debounceTimer = null

function fmtDate(iso) {
  return iso ? new Date(iso).toLocaleString('de-DE') : '—'
}

function rowClass(action) {
  if (action?.includes('delete') || action === 'login_failed')
    return 'bg-red-50 dark:bg-red-900/10'
  if (action?.includes('create') || action === 'login')
    return 'bg-green-50 dark:bg-green-900/10'
  return ''
}

function actionBadge(action) {
  if (!action) return 'bg-gray-100 text-gray-500 dark:bg-slate-700 dark:text-slate-400'
  if (action.includes('delete') || action === 'login_failed')
    return 'bg-red-100 text-red-700 dark:bg-red-900/40 dark:text-red-300'
  if (action.includes('create') || action === 'login')
    return 'bg-green-100 text-green-700 dark:bg-green-900/40 dark:text-green-300'
  if (action.includes('update') || action.includes('change'))
    return 'bg-yellow-100 text-yellow-700 dark:bg-yellow-900/40 dark:text-yellow-300'
  if (action.includes('upload') || action === 'inventory_sync')
    return 'bg-blue-100 text-blue-700 dark:bg-blue-900/40 dark:text-blue-300'
  return 'bg-gray-100 text-gray-600 dark:bg-slate-700 dark:text-slate-300'
}

function triggerDownload(blob, filename) {
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url; a.download = filename; a.click()
  URL.revokeObjectURL(url)
}

function downloadCSV() {
  const header = 'Zeit,Benutzer,Aktion,Ressource-Typ,Ressource-ID,Detail'
  const rows = entries.value.map(e =>
    [
      e.ts,
      e.username,
      e.action,
      e.resource_type ?? '',
      e.resource_id ?? '',
      `"${(e.detail ?? '').replace(/"/g, '""')}"`,
    ].join(',')
  )
  triggerDownload(
    new Blob([[header, ...rows].join('\n')], { type: 'text/csv' }),
    `autopatch-auditlog-${new Date().toISOString().slice(0,10)}.csv`,
  )
}

function downloadJSON() {
  triggerDownload(
    new Blob([JSON.stringify(entries.value, null, 2)], { type: 'application/json' }),
    `autopatch-auditlog-${new Date().toISOString().slice(0,10)}.json`,
  )
}

async function load() {
  const params = { limit: 200 }
  if (filter.action) params.action = filter.action
  if (filter.user)   params.user   = filter.user
  const { data } = await auditLogApi.list(params)
  entries.value = data
}

function debounceLoad() {
  clearTimeout(debounceTimer)
  debounceTimer = setTimeout(load, 300)
}

onMounted(async () => {
  const [e, a] = await Promise.all([
    auditLogApi.list({ limit: 200 }),
    auditLogApi.actions(),
  ])
  entries.value = e.data
  actions.value = a.data
})
</script>
