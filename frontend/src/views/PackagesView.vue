<template>
  <div class="flex gap-5 h-full">
    <!-- Host-Liste -->
    <div :class="selected ? 'w-80 flex-shrink-0' : 'flex-1'">
      <div class="flex items-center justify-between mb-5">
        <h1 class="text-xl font-bold">Paket-Inventar</h1>
        <span class="text-sm text-gray-400 dark:text-slate-500">{{ hosts.length }} Hosts</span>
      </div>

      <div class="bg-white dark:bg-slate-800 rounded-xl ring-1 ring-gray-200 dark:ring-slate-700 overflow-hidden">
        <div class="p-3 border-b border-gray-100 dark:border-slate-700">
          <input
            v-model="hostSearch"
            placeholder="Host suchen…"
            class="w-full text-sm px-3 py-1.5 rounded-lg border border-gray-200 dark:border-slate-600 bg-gray-50 dark:bg-slate-700 text-gray-800 dark:text-slate-100 placeholder-gray-400 dark:placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-ks-500"
          />
        </div>
        <div v-if="loading" class="p-6 text-center text-sm text-gray-400 dark:text-slate-500">Lade…</div>
        <div v-else-if="!filteredHosts.length" class="p-6 text-center text-sm text-gray-400 dark:text-slate-500">Keine Hosts gefunden.</div>
        <div
          v-for="h in filteredHosts"
          :key="h.id"
          @click="selectHost(h)"
          class="flex items-center gap-3 px-4 py-3 border-t border-gray-100 dark:border-slate-700 cursor-pointer transition-colors"
          :class="selected?.id === h.id
            ? 'bg-ks-50 dark:bg-ks-900/30 ring-inset ring-1 ring-ks-300 dark:ring-ks-700'
            : 'hover:bg-gray-50 dark:hover:bg-slate-700/40'"
        >
          <div class="flex-1 min-w-0">
            <div class="text-sm font-medium text-gray-800 dark:text-slate-100 truncate">{{ h.hostname }}</div>
            <div class="text-xs text-gray-400 dark:text-slate-500 truncate">{{ h.group_name || h.os_type }}</div>
          </div>
          <div class="text-right flex-shrink-0">
            <div v-if="snapInfo[h.id]" class="text-xs font-medium text-gray-600 dark:text-slate-300">
              {{ snapInfo[h.id].count }} Pkgs
            </div>
            <div v-else class="text-xs text-gray-300 dark:text-slate-600">kein Snapshot</div>
          </div>
          <svg class="w-4 h-4 text-gray-300 dark:text-slate-600 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5l7 7-7 7"/>
          </svg>
        </div>
      </div>
    </div>

    <!-- Detail-Panel -->
    <div v-if="selected" class="flex-1 min-w-0">
      <div class="flex items-center justify-between mb-5">
        <div>
          <h2 class="text-xl font-bold">{{ selected.hostname }}</h2>
          <div class="text-sm text-gray-400 dark:text-slate-500 mt-0.5">
            {{ selected.os_type }} · {{ selected.group_name || '–' }}
            <span v-if="packages.recorded_at" class="ml-2">
              · Snapshot: {{ fmtDate(packages.recorded_at) }}
            </span>
          </div>
        </div>
        <button
          @click="selected = null"
          class="p-1.5 rounded-lg text-gray-400 hover:text-gray-600 dark:hover:text-slate-200 hover:bg-gray-100 dark:hover:bg-slate-700 transition-colors"
          title="Schließen"
        >
          <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"/>
          </svg>
        </button>
      </div>

      <!-- Tabs -->
      <div class="flex gap-1 mb-4 border-b border-gray-200 dark:border-slate-700">
        <button
          v-for="t in tabs" :key="t.key"
          @click="activeTab = t.key"
          class="px-4 py-2 text-sm font-medium transition-colors border-b-2 -mb-px"
          :class="activeTab === t.key
            ? 'border-ks-600 text-ks-700 dark:text-ks-300 dark:border-ks-400'
            : 'border-transparent text-gray-500 dark:text-slate-400 hover:text-gray-700 dark:hover:text-slate-200'"
        >
          {{ t.label }}
          <span v-if="t.key === 'packages' && packages.packages?.length"
            class="ml-1.5 text-xs bg-gray-100 dark:bg-slate-700 text-gray-500 dark:text-slate-400 rounded-full px-1.5 py-0.5">
            {{ packages.packages.length }}
          </span>
        </button>
      </div>

      <!-- Tab: Pakete -->
      <div v-if="activeTab === 'packages'">
        <div v-if="detailLoading" class="text-center text-sm text-gray-400 py-10">Lade Pakete…</div>
        <div v-else-if="!packages.packages?.length" class="text-center text-sm text-gray-400 dark:text-slate-500 py-10">
          Noch kein Paket-Snapshot vorhanden.<br>
          <span class="text-xs mt-1 block">Wird nach dem nächsten erfolgreichen Patch-Job befüllt.</span>
        </div>
        <template v-else>
          <div class="mb-3">
            <input
              v-model="pkgSearch"
              placeholder="Paket suchen…"
              class="w-full text-sm px-3 py-1.5 rounded-lg border border-gray-200 dark:border-slate-600 bg-gray-50 dark:bg-slate-700 text-gray-800 dark:text-slate-100 placeholder-gray-400 focus:outline-none focus:ring-2 focus:ring-ks-500"
            />
          </div>
          <div class="bg-white dark:bg-slate-800 rounded-xl ring-1 ring-gray-200 dark:ring-slate-700 overflow-hidden">
            <div class="max-h-[60vh] overflow-y-auto">
              <table class="w-full text-left">
                <thead class="sticky top-0 bg-white dark:bg-slate-800">
                  <tr class="text-xs text-gray-400 dark:text-slate-500 uppercase border-b border-gray-100 dark:border-slate-700">
                    <th class="py-2 px-4">Paket</th>
                    <th class="py-2 px-4">Version</th>
                  </tr>
                </thead>
                <tbody>
                  <tr
                    v-for="p in filteredPackages"
                    :key="p.name"
                    class="border-t border-gray-50 dark:border-slate-700/50 hover:bg-gray-50 dark:hover:bg-slate-700/30"
                  >
                    <td class="py-1.5 px-4 text-sm font-mono text-gray-800 dark:text-slate-100">{{ p.name }}</td>
                    <td class="py-1.5 px-4 text-sm font-mono text-gray-500 dark:text-slate-400">{{ p.version }}</td>
                  </tr>
                </tbody>
              </table>
            </div>
            <div class="px-4 py-2 border-t border-gray-100 dark:border-slate-700 text-xs text-gray-400 dark:text-slate-500">
              {{ filteredPackages.length }} von {{ packages.packages.length }} Paketen
            </div>
          </div>
        </template>
      </div>

      <!-- Tab: Änderungen -->
      <div v-if="activeTab === 'diffs'">
        <div v-if="detailLoading" class="text-center text-sm text-gray-400 py-10">Lade Änderungen…</div>
        <div v-else-if="!diffs.length" class="text-center text-sm text-gray-400 dark:text-slate-500 py-10">
          Noch keine Paket-Änderungen vorhanden.
        </div>
        <div v-else class="space-y-4">
          <div
            v-for="d in diffs"
            :key="d.job_id"
            class="bg-white dark:bg-slate-800 rounded-xl ring-1 ring-gray-200 dark:ring-slate-700 overflow-hidden"
          >
            <div class="flex items-center justify-between px-4 py-3 border-b border-gray-100 dark:border-slate-700 bg-gray-50 dark:bg-slate-700/40">
              <div>
                <span class="text-sm font-medium text-gray-800 dark:text-slate-100">{{ d.job_name }}</span>
                <span class="ml-2 text-xs text-gray-400 dark:text-slate-500">#{{ d.job_id }}</span>
              </div>
              <span class="text-xs text-gray-400 dark:text-slate-500">{{ fmtDate(d.finished_at) }}</span>
            </div>
            <div v-if="!d.diff.length" class="px-4 py-3 text-sm text-gray-400 dark:text-slate-500">
              Keine Paketänderungen
            </div>
            <div v-else class="divide-y divide-gray-50 dark:divide-slate-700/50 max-h-64 overflow-y-auto">
              <div
                v-for="e in d.diff"
                :key="e.pkg"
                class="flex items-center gap-3 px-4 py-2"
              >
                <span
                  class="text-xs font-medium px-1.5 py-0.5 rounded flex-shrink-0 w-16 text-center"
                  :class="{
                    'bg-green-100 text-green-700 dark:bg-green-900/40 dark:text-green-300': e.action === 'upgraded' || e.action === 'added',
                    'bg-red-100 text-red-700 dark:bg-red-900/40 dark:text-red-300': e.action === 'removed',
                    'bg-blue-100 text-blue-700 dark:bg-blue-900/40 dark:text-blue-300': e.action === 'downgraded',
                  }"
                >{{ actionLabel(e.action) }}</span>
                <span class="text-sm font-mono text-gray-800 dark:text-slate-100 flex-1 truncate">{{ e.pkg }}</span>
                <span class="text-xs font-mono text-gray-400 dark:text-slate-500 flex-shrink-0">
                  <template v-if="e.from">{{ e.from }}</template>
                  <template v-if="e.from && e.to"> → </template>
                  <template v-if="e.to">{{ e.to }}</template>
                </span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { hostsApi, complianceApi } from '../api/index.js'

const hosts      = ref([])
const snapInfo   = ref({})
const hostSearch = ref('')
const loading    = ref(true)

const selected    = ref(null)
const activeTab   = ref('packages')
const detailLoading = ref(false)
const packages    = ref({ packages: [], recorded_at: null })
const diffs       = ref([])
const pkgSearch   = ref('')

const tabs = [
  { key: 'packages', label: 'Pakete' },
  { key: 'diffs',    label: 'Änderungen' },
]

const filteredHosts = computed(() => {
  const q = hostSearch.value.toLowerCase()
  return q ? hosts.value.filter(h => h.hostname.toLowerCase().includes(q) || (h.group_name || '').toLowerCase().includes(q)) : hosts.value
})

const filteredPackages = computed(() => {
  const q = pkgSearch.value.toLowerCase()
  return q ? (packages.value.packages || []).filter(p => p.name.toLowerCase().includes(q)) : (packages.value.packages || [])
})

function fmtDate(iso) {
  if (!iso) return '–'
  return new Date(iso).toLocaleString('de-DE')
}

function actionLabel(a) {
  return { upgraded: 'Update', added: 'Neu', removed: 'Entf.', downgraded: 'Downgrade' }[a] ?? a
}

async function selectHost(h) {
  selected.value = h
  activeTab.value = 'packages'
  pkgSearch.value = ''
  detailLoading.value = true
  packages.value = { packages: [], recorded_at: null }
  diffs.value = []
  try {
    const [pkgRes, diffRes] = await Promise.all([
      complianceApi.hostPackages(h.id),
      complianceApi.hostDiffs(h.id),
    ])
    packages.value = pkgRes.data
    diffs.value = diffRes.data
  } finally {
    detailLoading.value = false
  }
}

onMounted(async () => {
  loading.value = true
  try {
    const { data } = await hostsApi.list()
    hosts.value = data.filter(h => h.enabled)
    // Lade Snapshot-Infos für alle Hosts parallel (nur Metadaten)
    const results = await Promise.allSettled(
      hosts.value.map(h => complianceApi.hostPackages(h.id))
    )
    results.forEach((r, i) => {
      if (r.status === 'fulfilled' && r.value.data.packages?.length) {
        snapInfo.value[hosts.value[i].id] = { count: r.value.data.packages.length }
      }
    })
  } finally {
    loading.value = false
  }
})
</script>
