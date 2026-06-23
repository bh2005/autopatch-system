<template>
  <div class="flex flex-col h-full gap-4">

    <!-- Header -->
    <div class="flex items-center justify-between flex-shrink-0">
      <div>
        <h1 class="text-xl font-bold text-gray-900 dark:text-white">System-Logs</h1>
        <p class="text-xs text-gray-400 mt-0.5">
          Letzte {{ entries.length }} Einträge · In-Memory-Ringpuffer (max. 2000)
        </p>
      </div>
      <div class="flex items-center gap-2">
        <!-- Auto-Refresh -->
        <label class="flex items-center gap-1.5 text-sm text-gray-500 dark:text-slate-400 cursor-pointer select-none">
          <input type="checkbox" v-model="autoRefresh" class="accent-ks-600" />
          Auto (5s)
        </label>
        <button class="btn-ghost text-sm" :disabled="loading" @click="load">
          {{ loading ? 'Lädt…' : 'Aktualisieren' }}
        </button>
        <button class="btn-ghost text-sm" @click="download" title="Als TXT herunterladen">
          ↓ TXT
        </button>
        <button class="btn-ghost text-sm" @click="downloadCSV" title="Gefilterte Logs als CSV">
          ↓ CSV
        </button>
        <button class="btn-ghost text-sm" @click="downloadJSON" title="Gefilterte Logs als JSON">
          ↓ JSON
        </button>
      </div>
    </div>

    <!-- Filter bar -->
    <div class="flex items-center gap-2 flex-wrap flex-shrink-0">
      <div class="flex gap-1">
        <button
          v-for="l in levels" :key="l.value"
          @click="levelFilter = l.value"
          class="px-2.5 py-1 rounded-full text-xs font-medium border transition-colors"
          :class="levelFilter === l.value ? l.active : 'border-gray-200 dark:border-slate-600 text-gray-500 dark:text-slate-400 hover:border-gray-300'"
        >{{ l.label }} <span class="opacity-60">({{ countFor(l.value) }})</span></button>
      </div>
      <div class="flex-1 min-w-48">
        <input
          v-model="search"
          class="input text-sm w-full"
          placeholder="Suchen… (Logger, Nachricht)"
        />
      </div>
      <label class="flex items-center gap-1.5 text-sm text-gray-500 dark:text-slate-400 cursor-pointer select-none">
        <input type="checkbox" v-model="autoScroll" class="accent-ks-600" />
        Auto-Scroll
      </label>
    </div>

    <!-- Log table -->
    <div
      ref="tableWrap"
      class="flex-1 overflow-y-auto bg-slate-950 rounded-xl ring-1 ring-slate-700 min-h-0"
    >
      <table class="w-full text-xs font-mono">
        <thead class="sticky top-0 bg-slate-900 z-10">
          <tr>
            <th class="text-left py-2 px-3 text-slate-400 font-semibold w-44">Zeit</th>
            <th class="text-left py-2 px-2 text-slate-400 font-semibold w-20">Level</th>
            <th class="text-left py-2 px-2 text-slate-400 font-semibold w-40 hidden lg:table-cell">Logger</th>
            <th class="text-left py-2 px-2 text-slate-400 font-semibold">Nachricht</th>
          </tr>
        </thead>
        <tbody>
          <template v-for="(e, idx) in filtered" :key="idx">
            <tr
              class="border-t border-slate-800/50 hover:bg-slate-800/40 transition-colors"
              @click="expandedIdx = expandedIdx === idx ? null : idx"
              :class="e.exc ? 'cursor-pointer' : ''"
            >
              <td class="py-1 px-3 text-slate-500 whitespace-nowrap">{{ fmtTs(e.ts) }}</td>
              <td class="py-1 px-2 whitespace-nowrap">
                <span class="px-1.5 py-0.5 rounded text-xs font-bold" :class="levelClass(e.level)">
                  {{ e.level }}
                </span>
              </td>
              <td class="py-1 px-2 text-slate-400 truncate max-w-xs hidden lg:table-cell">{{ e.logger }}</td>
              <td class="py-1 px-2 break-all" :class="msgClass(e.level)">
                {{ e.message }}
                <span v-if="e.exc" class="ml-1 text-slate-500 text-xs">▸ traceback</span>
              </td>
            </tr>
            <!-- Expandable traceback -->
            <tr v-if="expandedIdx === idx && e.exc" class="bg-slate-900/80">
              <td colspan="4" class="px-3 pb-2 pt-0">
                <pre class="text-red-400 text-xs whitespace-pre-wrap break-all overflow-x-auto max-h-64">{{ e.exc }}</pre>
              </td>
            </tr>
          </template>
          <tr v-if="!filtered.length && !loading">
            <td colspan="4" class="py-12 text-center text-slate-500">
              {{ search || levelFilter !== 'ALL' ? 'Keine Einträge für diesen Filter' : 'Noch keine Log-Einträge' }}
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- Footer stats -->
    <div class="flex items-center gap-4 text-xs text-gray-400 dark:text-slate-500 flex-shrink-0">
      <span>{{ filtered.length }} / {{ entries.length }} Einträge</span>
      <span v-if="lastRefresh">Zuletzt: {{ lastRefresh }}</span>
      <span v-for="l in ['ERROR','WARNING']" :key="l">
        <span v-if="countFor(l) > 0" :class="l === 'ERROR' ? 'text-red-500' : 'text-orange-400'" class="font-semibold">
          {{ countFor(l) }} {{ l }}
        </span>
      </span>
    </div>

  </div>
</template>

<script setup>
import { ref, computed, watch, nextTick, onMounted, onUnmounted } from 'vue'
import { syslogsApi } from '../api/index.js'

const entries     = ref([])
const loading     = ref(false)
const levelFilter = ref('ALL')
const search      = ref('')
const autoRefresh = ref(false)
const autoScroll  = ref(true)
const expandedIdx = ref(null)
const lastRefresh = ref('')
const tableWrap   = ref(null)
let   timer       = null

const levels = [
  { value: 'ALL',      label: 'Alle',     active: 'bg-slate-700 text-slate-100 border-slate-600' },
  { value: 'ERROR',    label: 'Error',    active: 'bg-red-900 text-red-200 border-red-700' },
  { value: 'WARNING',  label: 'Warning',  active: 'bg-orange-900 text-orange-200 border-orange-700' },
  { value: 'INFO',     label: 'Info',     active: 'bg-blue-900 text-blue-200 border-blue-700' },
  { value: 'DEBUG',    label: 'Debug',    active: 'bg-slate-800 text-slate-300 border-slate-600' },
  { value: 'CRITICAL', label: 'Critical', active: 'bg-red-950 text-red-100 border-red-800' },
]

const filtered = computed(() => {
  let list = entries.value
  if (levelFilter.value !== 'ALL') list = list.filter(e => e.level === levelFilter.value)
  if (search.value.trim()) {
    const q = search.value.toLowerCase()
    list = list.filter(e =>
      e.message.toLowerCase().includes(q) || e.logger.toLowerCase().includes(q)
    )
  }
  return list
})

function countFor(level) {
  if (level === 'ALL') return entries.value.length
  return entries.value.filter(e => e.level === level).length
}

function levelClass(level) {
  return {
    ERROR:    'bg-red-900/80 text-red-300',
    CRITICAL: 'bg-red-950 text-red-200',
    WARNING:  'bg-orange-900/80 text-orange-300',
    INFO:     'bg-blue-900/60 text-blue-300',
    DEBUG:    'bg-slate-700 text-slate-400',
  }[level] ?? 'bg-slate-700 text-slate-400'
}

function msgClass(level) {
  return {
    ERROR:    'text-red-300',
    CRITICAL: 'text-red-200',
    WARNING:  'text-orange-300',
    INFO:     'text-slate-200',
    DEBUG:    'text-slate-500',
  }[level] ?? 'text-slate-300'
}

function fmtTs(ts) {
  if (!ts) return '—'
  return ts.replace('T', ' ').replace('Z', '')
}

async function load() {
  loading.value = true
  try {
    const { data } = await syslogsApi.list('ALL', 2000)
    entries.value = data
    lastRefresh.value = new Date().toLocaleTimeString('de-DE')
    if (autoScroll.value) {
      await nextTick()
      if (tableWrap.value) tableWrap.value.scrollTop = tableWrap.value.scrollHeight
    }
  } catch {
    // silently ignore
  } finally {
    loading.value = false
  }
}

function triggerDownload(blob, filename) {
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url; a.download = filename; a.click()
  URL.revokeObjectURL(url)
}

function download() {
  const lines = filtered.value.map(e =>
    `${e.ts} [${e.level.padEnd(8)}] ${e.logger} — ${e.message}${e.exc ? '\n' + e.exc : ''}`
  ).join('\n')
  triggerDownload(new Blob([lines], { type: 'text/plain' }), `autopatch-logs-${new Date().toISOString().slice(0,19)}.txt`)
}

function downloadCSV() {
  const header = 'Zeit,Level,Logger,Nachricht'
  const rows = filtered.value.map(e =>
    [e.ts, e.level, e.logger, `"${(e.message ?? '').replace(/"/g, '""')}"`].join(',')
  )
  triggerDownload(
    new Blob([[header, ...rows].join('\n')], { type: 'text/csv' }),
    `autopatch-logs-${new Date().toISOString().slice(0,10)}.csv`,
  )
}

function downloadJSON() {
  const payload = filtered.value.map(e => ({
    ts: e.ts, level: e.level, logger: e.logger, message: e.message,
    ...(e.exc ? { traceback: e.exc } : {}),
  }))
  triggerDownload(
    new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' }),
    `autopatch-logs-${new Date().toISOString().slice(0,10)}.json`,
  )
}

watch(autoRefresh, (on) => {
  if (timer) clearInterval(timer)
  if (on) timer = setInterval(load, 5000)
})

onMounted(load)
onUnmounted(() => { if (timer) clearInterval(timer) })
</script>
