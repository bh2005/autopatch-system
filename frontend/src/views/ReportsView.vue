<template>
  <div>
    <div class="flex items-center justify-between mb-5">
      <h1 class="text-xl font-bold">Reports</h1>
    </div>

    <div class="bg-white dark:bg-slate-800 rounded-xl ring-1 ring-gray-200 dark:ring-slate-700 overflow-x-auto">
      <table class="w-full text-left">
        <thead>
          <tr class="text-xs text-gray-400 dark:text-slate-500 uppercase border-b border-gray-100 dark:border-slate-700">
            <th class="py-2.5 px-4">#</th>
            <th class="py-2.5 px-4">Job Name</th>
            <th class="py-2.5 px-4">Hosts</th>
            <th class="py-2.5 px-4">Erfolg</th>
            <th class="py-2.5 px-4">Fehler</th>
            <th class="py-2.5 px-4">Status</th>
            <th class="py-2.5 px-4">Datum</th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="r in history"
            :key="r.id"
            class="border-t border-gray-100 dark:border-slate-700 hover:bg-gray-50 dark:hover:bg-slate-700/40 cursor-pointer transition-colors"
            @click="selected = r"
          >
            <td class="py-2.5 px-4 text-sm text-gray-500 dark:text-slate-400">{{ r.id }}</td>
            <td class="py-2.5 px-4 text-sm font-medium text-gray-800 dark:text-slate-100">{{ r.name }}</td>
            <td class="py-2.5 px-4 text-sm text-gray-500 dark:text-slate-400">{{ r.host_count }}</td>
            <td class="py-2.5 px-4 text-sm text-green-600 dark:text-green-400 font-medium">{{ r.success_count }}</td>
            <td class="py-2.5 px-4 text-sm text-red-600 dark:text-red-400 font-medium">{{ r.failed_count }}</td>
            <td class="py-2.5 px-4">
              <span class="badge" :class="statusClass(r.status)">{{ r.status }}</span>
            </td>
            <td class="py-2.5 px-4 text-xs text-gray-400 dark:text-slate-500">{{ fmtDate(r.created_at) }}</td>
          </tr>
        </tbody>
      </table>
      <div v-if="!history.length" class="text-gray-400 dark:text-slate-500 text-sm p-6 text-center">
        Noch keine Job-Historie vorhanden.
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { reportsApi } from '../api/index.js'

const history  = ref([])
const selected = ref(null)

function statusClass(s) {
  return {
    pending: 'bg-gray-100 text-gray-600 dark:bg-slate-700 dark:text-slate-300',
    running: 'bg-blue-100 text-blue-700 dark:bg-blue-900/40 dark:text-blue-300',
    success: 'bg-green-100 text-green-700 dark:bg-green-900/40 dark:text-green-300',
    failed:  'bg-red-100 text-red-700 dark:bg-red-900/40 dark:text-red-300',
    partial: 'bg-yellow-100 text-yellow-700 dark:bg-yellow-900/40 dark:text-yellow-300',
  }[s] ?? 'bg-gray-100 text-gray-600 dark:bg-slate-700 dark:text-slate-300'
}

function fmtDate(iso) { return new Date(iso).toLocaleString('de-DE') }

onMounted(async () => {
  const { data } = await reportsApi.history()
  history.value = data
})
</script>
