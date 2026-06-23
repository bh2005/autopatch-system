<template>
  <div>
    <div class="flex items-center justify-between mb-5">
      <h1 class="text-xl font-bold text-gray-900 dark:text-white">Lynis Hardening Audit</h1>
      <button
        @click="showStartModal = true"
        class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-sm font-medium bg-ks-600 text-white hover:bg-ks-700 transition"
      >
        <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M14.752 11.168l-3.197-2.132A1 1 0 0010 9.87v4.263a1 1 0 001.555.832l3.197-2.132a1 1 0 000-1.664z"/>
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M21 12a9 9 0 11-18 0 9 9 0 0118 0z"/>
        </svg>
        Audit starten
      </button>
    </div>

    <!-- Host-Übersicht -->
    <div class="bg-white dark:bg-slate-800 rounded-xl ring-1 ring-gray-200 dark:ring-slate-700 overflow-hidden mb-4">
      <div class="px-4 py-2.5 border-b border-gray-100 dark:border-slate-700">
        <span class="text-sm font-semibold text-gray-800 dark:text-slate-100">Hardening Score pro Host</span>
        <span v-if="lastRefreshed" class="ml-2 text-xs text-gray-400 dark:text-slate-500">Stand: {{ lastRefreshed }}</span>
      </div>

      <div v-if="loading" class="px-4 py-8 text-center text-sm text-gray-400 dark:text-slate-500">
        Lade Lynis-Daten…
      </div>
      <table v-else class="w-full text-left">
        <thead>
          <tr class="text-[11px] uppercase text-gray-400 dark:text-slate-500 tracking-wide">
            <th class="px-4 py-2">Host</th>
            <th class="px-4 py-2">Gruppe</th>
            <th class="px-4 py-2">Score</th>
            <th class="px-4 py-2 hidden md:table-cell">Version</th>
            <th class="px-4 py-2 hidden md:table-cell">Warnungen</th>
            <th class="px-4 py-2 hidden lg:table-cell">Vorschläge</th>
            <th class="px-4 py-2 hidden lg:table-cell">Letzter Audit</th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="row in sortedHosts"
            :key="row.id"
            class="border-t border-gray-50 dark:border-slate-700/60 hover:bg-gray-50 dark:hover:bg-slate-700/40 cursor-pointer text-sm"
            @click="selectHost(row)"
          >
            <td class="px-4 py-2.5 font-medium text-gray-800 dark:text-slate-100">{{ row.hostname }}</td>
            <td class="px-4 py-2.5 text-gray-500 dark:text-slate-400 text-xs">{{ row.group ?? '—' }}</td>
            <td class="px-4 py-2.5">
              <template v-if="row.hardening_index != null">
                <div class="flex items-center gap-2">
                  <div class="w-20 h-2 rounded-full bg-gray-100 dark:bg-slate-700 overflow-hidden">
                    <div
                      class="h-full rounded-full transition-all"
                      :class="scoreBarClass(row.hardening_index)"
                      :style="{ width: row.hardening_index + '%' }"
                    ></div>
                  </div>
                  <span class="font-semibold text-sm" :class="scoreTextClass(row.hardening_index)">
                    {{ row.hardening_index }}
                  </span>
                </div>
              </template>
              <span v-else class="text-gray-400 dark:text-slate-500 text-xs italic">Kein Audit</span>
            </td>
            <td class="px-4 py-2.5 hidden md:table-cell text-gray-500 dark:text-slate-400 text-xs">{{ row.lynis_version ?? '—' }}</td>
            <td class="px-4 py-2.5 hidden md:table-cell">
              <span
                v-if="row.warnings != null"
                class="inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium"
                :class="row.warnings > 0 ? 'bg-red-100 text-red-700 dark:bg-red-900/40 dark:text-red-300' : 'bg-green-100 text-green-700 dark:bg-green-900/40 dark:text-green-300'"
              >
                {{ row.warnings }} {{ row.warnings === 1 ? 'Warnung' : 'Warnungen' }}
              </span>
              <span v-else class="text-gray-400 dark:text-slate-500 text-xs">—</span>
            </td>
            <td class="px-4 py-2.5 hidden lg:table-cell text-gray-500 dark:text-slate-400 text-xs">
              {{ row.suggestions != null ? row.suggestions : '—' }}
            </td>
            <td class="px-4 py-2.5 hidden lg:table-cell text-xs text-gray-400 dark:text-slate-500">
              {{ row.checked_at ? fmtDate(row.checked_at) : '—' }}
            </td>
          </tr>
        </tbody>
      </table>
      <div v-if="!loading && !sortedHosts.length" class="px-4 py-6 text-sm text-gray-400 dark:text-slate-500 text-center">
        Keine Hosts gefunden.
      </div>
    </div>

    <!-- Host-Detail -->
    <div v-if="selected" class="space-y-4">

      <!-- Audit-Verlauf (klickbar) -->
      <div class="bg-white dark:bg-slate-800 rounded-xl ring-1 ring-gray-200 dark:ring-slate-700 overflow-hidden">
        <div class="flex items-center justify-between px-4 py-2.5 border-b border-gray-100 dark:border-slate-700">
          <span class="text-sm font-semibold text-gray-800 dark:text-slate-100">
            Verlauf: {{ selected.hostname }}
          </span>
          <button @click="selected = null; activeEntry = null" class="text-xs text-gray-400 dark:text-slate-500 hover:text-gray-600 dark:hover:text-slate-300">
            Schließen ×
          </button>
        </div>
        <div v-if="historyLoading" class="px-4 py-6 text-center text-sm text-gray-400">Lade Verlauf…</div>
        <table v-else-if="history.length" class="w-full text-left text-sm">
          <thead>
            <tr class="text-[11px] uppercase text-gray-400 dark:text-slate-500 tracking-wide">
              <th class="px-4 py-2">Score</th>
              <th class="px-4 py-2">Warnungen</th>
              <th class="px-4 py-2">Vorschläge</th>
              <th class="px-4 py-2 hidden md:table-cell">Version</th>
              <th class="px-4 py-2">Datum</th>
              <th class="px-4 py-2 hidden md:table-cell">Job</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="h in history" :key="h.id"
              class="border-t border-gray-50 dark:border-slate-700/60 cursor-pointer text-sm"
              :class="activeEntry?.id === h.id
                ? 'bg-ks-50 dark:bg-ks-900/30'
                : 'hover:bg-gray-50 dark:hover:bg-slate-700/40'"
              @click="activeEntry = h"
            >
              <td class="px-4 py-2">
                <span class="font-semibold" :class="scoreTextClass(h.hardening_index)">{{ h.hardening_index }}</span>
              </td>
              <td class="px-4 py-2">
                <span :class="h.warnings > 0 ? 'text-red-600 dark:text-red-400 font-medium' : 'text-green-600 dark:text-green-400'">
                  {{ h.warnings }} {{ h.warnings === 1 ? 'Warnung' : 'Warnungen' }}
                </span>
              </td>
              <td class="px-4 py-2 text-gray-500 dark:text-slate-400">{{ h.suggestions }} Vorschläge</td>
              <td class="px-4 py-2 hidden md:table-cell text-gray-400 dark:text-slate-500 text-xs">{{ h.lynis_version ?? '—' }}</td>
              <td class="px-4 py-2 text-xs text-gray-400 dark:text-slate-500 whitespace-nowrap">{{ fmtDate(h.checked_at) }}</td>
              <td class="px-4 py-2 hidden md:table-cell text-xs">
                <router-link v-if="h.job_id" to="/jobs" class="text-ks-500 hover:underline">#{{ h.job_id }}</router-link>
                <span v-else class="text-gray-400">—</span>
              </td>
            </tr>
          </tbody>
        </table>
        <div v-else class="px-4 py-6 text-sm text-gray-400 dark:text-slate-500 text-center">
          Noch keine Audit-Ergebnisse für diesen Host.
        </div>
      </div>

      <!-- Warnungen & Vorschläge des ausgewählten Eintrags -->
      <div v-if="activeEntry" class="grid grid-cols-1 xl:grid-cols-2 gap-4">

        <!-- Warnungen -->
        <div class="bg-white dark:bg-slate-800 rounded-xl ring-1 ring-gray-200 dark:ring-slate-700 overflow-hidden">
          <div class="px-4 py-2.5 border-b border-gray-100 dark:border-slate-700 flex items-center gap-2">
            <span class="w-2 h-2 rounded-full bg-red-500 flex-shrink-0"></span>
            <span class="text-sm font-semibold text-gray-800 dark:text-slate-100">
              Warnungen ({{ activeEntry.details?.warnings?.length ?? 0 }})
            </span>
            <span class="text-xs text-gray-400 dark:text-slate-500 ml-auto">{{ fmtDate(activeEntry.checked_at) }}</span>
          </div>
          <div v-if="!activeEntry.details?.warnings?.length" class="px-4 py-4 text-sm text-green-600 dark:text-green-400 text-center">
            Keine Warnungen
          </div>
          <ul v-else class="divide-y divide-gray-50 dark:divide-slate-700/60">
            <li v-for="(w, i) in activeEntry.details.warnings" :key="i" class="px-4 py-2.5 text-sm">
              <span class="font-mono text-xs font-bold text-red-600 dark:text-red-400">{{ w.split('|')[0] }}</span>
              <span class="text-gray-700 dark:text-slate-300 ml-2">{{ w.split('|')[1] ?? '' }}</span>
            </li>
          </ul>
        </div>

        <!-- Vorschläge -->
        <div class="bg-white dark:bg-slate-800 rounded-xl ring-1 ring-gray-200 dark:ring-slate-700 overflow-hidden">
          <div class="px-4 py-2.5 border-b border-gray-100 dark:border-slate-700 flex items-center gap-2">
            <span class="w-2 h-2 rounded-full bg-yellow-400 flex-shrink-0"></span>
            <span class="text-sm font-semibold text-gray-800 dark:text-slate-100">
              Vorschläge ({{ activeEntry.details?.suggestions?.length ?? 0 }})
            </span>
          </div>
          <div v-if="!activeEntry.details?.suggestions?.length" class="px-4 py-4 text-sm text-gray-400 dark:text-slate-500 text-center">
            Keine Vorschläge
          </div>
          <ul v-else class="divide-y divide-gray-50 dark:divide-slate-700/60 max-h-96 overflow-y-auto">
            <li v-for="(s, i) in activeEntry.details.suggestions" :key="i" class="px-4 py-2 text-sm">
              <span class="font-mono text-xs font-bold text-yellow-600 dark:text-yellow-400">{{ s.split('|')[0] }}</span>
              <span class="text-gray-700 dark:text-slate-300 ml-2">{{ s.split('|')[1] ?? '' }}</span>
            </li>
          </ul>
        </div>

      </div>
      <div v-else-if="history.length" class="text-xs text-gray-400 dark:text-slate-500 text-center py-2">
        Audit-Eintrag anklicken um Warnungen und Vorschläge zu sehen
      </div>
    </div>

    <!-- Modal: Audit starten -->
    <div v-if="showStartModal" class="fixed inset-0 z-50 flex items-center justify-center bg-black/50">
      <div class="bg-white dark:bg-slate-800 rounded-2xl shadow-2xl w-full max-w-md mx-4 p-6">
        <h2 class="text-lg font-bold text-gray-900 dark:text-white mb-4">Lynis Audit starten</h2>

        <div class="space-y-4">
          <div>
            <label class="block text-sm font-medium text-gray-700 dark:text-slate-300 mb-1">Ziel</label>
            <select v-model="form.target_type" class="w-full px-3 py-2 rounded-lg border border-gray-300 dark:border-slate-600 bg-white dark:bg-slate-900 text-sm text-gray-900 dark:text-white">
              <option value="all">Alle Hosts</option>
              <option value="group">Gruppe</option>
              <option value="host">Einzelner Host</option>
            </select>
          </div>

          <div v-if="form.target_type === 'group'">
            <label class="block text-sm font-medium text-gray-700 dark:text-slate-300 mb-1">Gruppe</label>
            <input v-model="form.target_value" type="text" placeholder="z.B. server01" class="w-full px-3 py-2 rounded-lg border border-gray-300 dark:border-slate-600 bg-white dark:bg-slate-900 text-sm text-gray-900 dark:text-white" />
          </div>
          <div v-if="form.target_type === 'host'">
            <label class="block text-sm font-medium text-gray-700 dark:text-slate-300 mb-1">Hostname / IP</label>
            <input v-model="form.target_value" type="text" placeholder="z.B. server01" class="w-full px-3 py-2 rounded-lg border border-gray-300 dark:border-slate-600 bg-white dark:bg-slate-900 text-sm text-gray-900 dark:text-white" />
          </div>

          <p class="text-xs text-gray-500 dark:text-slate-400">
            Lynis wird auf den Zielhosts installiert (falls nötig) und ein vollständiger Security-Audit gestartet.
            Dauer ca. 1–3 Min. pro Host.
          </p>
        </div>

        <div v-if="startError" class="mt-3 text-sm text-red-600 dark:text-red-400">{{ startError }}</div>

        <div class="flex gap-3 mt-6">
          <button
            @click="showStartModal = false; startError = ''"
            class="flex-1 px-4 py-2 rounded-lg border border-gray-300 dark:border-slate-600 text-sm text-gray-700 dark:text-slate-300 hover:bg-gray-50 dark:hover:bg-slate-700"
          >Abbrechen</button>
          <button
            @click="startAudit"
            :disabled="starting"
            class="flex-1 px-4 py-2 rounded-lg bg-ks-600 text-white text-sm font-medium hover:bg-ks-700 disabled:opacity-50 transition"
          >
            {{ starting ? 'Starte…' : 'Audit starten' }}
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { lynisApi, jobsApi } from '../api/index.js'

const loading       = ref(false)
const hosts         = ref([])
const lastRefreshed = ref('')
const selected       = ref(null)
const activeEntry    = ref(null)
const history        = ref([])
const historyLoading = ref(false)
const showStartModal = ref(false)
const starting       = ref(false)
const startError     = ref('')

const form = ref({ target_type: 'all', target_value: '' })

const sortedHosts = computed(() =>
  [...hosts.value].sort((a, b) => {
    if (a.hardening_index == null && b.hardening_index == null) return 0
    if (a.hardening_index == null) return 1
    if (b.hardening_index == null) return -1
    return a.hardening_index - b.hardening_index
  })
)

function scoreBarClass(score) {
  if (score >= 80) return 'bg-green-500'
  if (score >= 60) return 'bg-yellow-400'
  return 'bg-red-500'
}

function scoreTextClass(score) {
  if (score >= 80) return 'text-green-600 dark:text-green-400'
  if (score >= 60) return 'text-yellow-600 dark:text-yellow-400'
  return 'text-red-600 dark:text-red-400'
}

function fmtDate(iso) {
  return new Date(iso).toLocaleString('de-DE', {
    day: '2-digit', month: '2-digit', year: '2-digit',
    hour: '2-digit', minute: '2-digit',
  })
}

async function load() {
  loading.value = true
  try {
    const { data } = await lynisApi.summary()
    hosts.value = data
    lastRefreshed.value = new Date().toLocaleTimeString('de-DE')
  } finally {
    loading.value = false
  }
}

async function selectHost(row) {
  selected.value = row
  activeEntry.value = null
  historyLoading.value = true
  history.value = []
  try {
    const { data } = await lynisApi.hostHistory(row.id)
    history.value = data
    // Neuesten Eintrag direkt vorauswählen
    if (data.length) activeEntry.value = data[0]
  } finally {
    historyLoading.value = false
  }
}

async function startAudit() {
  starting.value = true
  startError.value = ''
  try {
    await jobsApi.create({
      name: `Lynis Audit – ${form.value.target_type === 'all' ? 'Alle Hosts' : form.value.target_value}`,
      job_type: 'lynis',
      scan_method: 'osv',
      target_type: form.value.target_type,
      target_value: form.value.target_value || null,
    })
    showStartModal.value = false
    form.value = { target_type: 'all', target_value: '' }
    await load()
  } catch (e) {
    startError.value = e.response?.data?.detail ?? `Fehler: ${e.message}`
  } finally {
    starting.value = false
  }
}

onMounted(load)
</script>
