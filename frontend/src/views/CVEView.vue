<template>
  <div>
    <div class="flex items-center justify-between mb-6">
      <div>
        <h1 class="text-xl font-bold">CVE-Feed</h1>
        <p class="text-sm text-gray-500 dark:text-gray-400 mt-0.5">
          Vulnerability-Check installierter Pakete via
          <a href="https://osv.dev" target="_blank" class="text-ks-600 dark:text-ks-300 hover:underline">OSV.dev</a>
        </p>
      </div>
      <button class="btn-ghost text-sm" @click="loadSummary" :disabled="summaryLoading">
        {{ summaryLoading ? 'Lädt…' : 'Aktualisieren' }}
      </button>
    </div>

    <!-- Summary banner: critical hosts -->
    <div
      v-if="criticalHosts.length"
      class="mb-5 rounded-xl bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 px-4 py-3 flex items-center gap-3"
    >
      <span class="text-red-600 font-bold text-lg">⚠</span>
      <span class="text-sm text-red-700 dark:text-red-300 font-medium">
        {{ criticalHosts.length }} Host{{ criticalHosts.length > 1 ? 's' : '' }} mit kritischen CVEs:
        {{ criticalHosts.map(h => h.hostname).join(', ') }}
      </span>
    </div>

    <!-- Host table -->
    <div class="card overflow-hidden p-0">
      <div v-if="summaryLoading && !summaryRows.length" class="py-12 text-center text-gray-400 text-sm">
        Lade Übersicht…
      </div>

      <table v-else class="w-full text-sm">
        <thead>
          <tr class="border-b border-gray-200 dark:border-slate-700 bg-gray-50 dark:bg-slate-900/40">
            <th class="text-left py-2.5 px-4 font-semibold text-gray-600 dark:text-gray-300">Host</th>
            <th class="text-left py-2.5 px-4 font-semibold text-gray-600 dark:text-gray-300 hidden sm:table-cell">OS</th>
            <th class="text-left py-2.5 px-4 font-semibold text-gray-600 dark:text-gray-300 hidden md:table-cell">Letzter Check</th>
            <th class="text-center py-2.5 px-3 font-semibold text-red-600">Crit</th>
            <th class="text-center py-2.5 px-3 font-semibold text-orange-500">High</th>
            <th class="text-center py-2.5 px-3 font-semibold text-yellow-600 hidden sm:table-cell">Med</th>
            <th class="text-center py-2.5 px-3 font-semibold text-gray-400 hidden sm:table-cell">Low</th>
            <th class="py-2.5 px-4"></th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="h in tableRows"
            :key="h.id"
            class="border-b border-gray-100 dark:border-slate-800 hover:bg-gray-50/60 dark:hover:bg-slate-800/40 transition-colors"
          >
            <td class="py-2.5 px-4 font-medium text-gray-800 dark:text-gray-100">
              {{ h.hostname }}
              <span v-if="h.group_name" class="text-xs text-gray-400 ml-1">{{ h.group_name }}</span>
            </td>
            <td class="py-2.5 px-4 hidden sm:table-cell">
              <span class="badge text-xs" :class="osBadge(h.os_type)">{{ h.os_type }}</span>
            </td>
            <td class="py-2.5 px-4 text-xs text-gray-400 hidden md:table-cell">
              {{ h.checked_at ? fmtDate(h.checked_at) : '—' }}
            </td>
            <td class="py-2.5 px-3 text-center">
              <span v-if="h.critical_count" class="font-bold text-red-600">{{ h.critical_count }}</span>
              <span v-else-if="h.checked_at" class="text-gray-300 dark:text-slate-600">0</span>
              <span v-else class="text-gray-300 dark:text-slate-600">—</span>
            </td>
            <td class="py-2.5 px-3 text-center">
              <span v-if="h.high_count" class="font-semibold text-orange-500">{{ h.high_count }}</span>
              <span v-else-if="h.checked_at" class="text-gray-300 dark:text-slate-600">0</span>
              <span v-else class="text-gray-300 dark:text-slate-600">—</span>
            </td>
            <td class="py-2.5 px-3 text-center hidden sm:table-cell">
              <span v-if="h.medium_count" class="text-yellow-600">{{ h.medium_count }}</span>
              <span v-else-if="h.checked_at" class="text-gray-300 dark:text-slate-600">0</span>
              <span v-else class="text-gray-300 dark:text-slate-600">—</span>
            </td>
            <td class="py-2.5 px-3 text-center hidden sm:table-cell">
              <span v-if="h.low_count" class="text-gray-400">{{ h.low_count }}</span>
              <span v-else-if="h.checked_at" class="text-gray-300 dark:text-slate-600">0</span>
              <span v-else class="text-gray-300 dark:text-slate-600">—</span>
            </td>
            <td class="py-2.5 px-4 text-right">
              <button
                class="btn-ghost text-xs"
                :class="h.critical_count ? 'text-red-600 border-red-200 hover:bg-red-50' : ''"
                @click="openModal(h)"
              >
                {{ h.checked_at ? 'Details' : 'Prüfen' }}
              </button>
            </td>
          </tr>

          <!-- Hosts without a check yet -->
          <tr
            v-for="h in uncheckedHosts"
            :key="'uc-' + h.id"
            class="border-b border-gray-100 dark:border-slate-800 hover:bg-gray-50/60 dark:hover:bg-slate-800/40 transition-colors opacity-60"
          >
            <td class="py-2.5 px-4 font-medium text-gray-700 dark:text-gray-200">{{ h.hostname }}</td>
            <td class="py-2.5 px-4 hidden sm:table-cell">
              <span class="badge text-xs" :class="osBadge(h.os_type)">{{ h.os_type }}</span>
            </td>
            <td class="py-2.5 px-4 text-xs text-gray-300 hidden md:table-cell">noch nicht geprüft</td>
            <td colspan="4" class="py-2.5 px-3 text-center text-gray-300 text-xs hidden sm:table-cell">—</td>
            <td class="py-2.5 px-4 text-right">
              <button class="btn-ghost text-xs" @click="openModalForHost(h)">Prüfen</button>
            </td>
          </tr>

          <tr v-if="!tableRows.length && !uncheckedHosts.length && !summaryLoading">
            <td colspan="8" class="py-12 text-center text-gray-400">Keine Hosts vorhanden</td>
          </tr>
        </tbody>
      </table>
    </div>

    <CVEModal
      :show="!!selectedEntry"
      :host="selectedEntry"
      :initial-result="selectedResult"
      @close="selectedEntry = null; selectedResult = null"
      @checked="onChecked"
    />
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { hostsApi, cveApi } from '../api/index.js'
import CVEModal from '../components/CVEModal.vue'

const summaryRows   = ref([])
const allHosts      = ref([])
const summaryLoading = ref(false)
const selectedEntry  = ref(null)
const selectedResult = ref(null)

const summaryMap = computed(() => {
  const m = {}
  summaryRows.value.forEach(r => { m[r.host_id] = r })
  return m
})

const tableRows = computed(() =>
  summaryRows.value.map(r => ({ ...r, id: r.host_id }))
)

const uncheckedHosts = computed(() =>
  allHosts.value.filter(h => !summaryMap.value[h.id])
)

const criticalHosts = computed(() =>
  summaryRows.value.filter(r => r.critical_count > 0)
)

async function loadSummary() {
  summaryLoading.value = true
  try {
    const [{ data: hosts }, { data: summary }] = await Promise.all([
      hostsApi.list(),
      cveApi.summary(),
    ])
    allHosts.value    = hosts
    summaryRows.value = summary
  } catch {
    // silently fail — user sees empty state
  } finally {
    summaryLoading.value = false
  }
}

function openModal(row) {
  selectedEntry.value  = { id: row.host_id, hostname: row.hostname, os_type: row.os_type }
  selectedResult.value = row
}

function openModalForHost(host) {
  selectedEntry.value  = host
  selectedResult.value = null
}

function onChecked(data) {
  loadSummary()
}

function fmtDate(iso) {
  return new Date(iso).toLocaleString('de-DE')
}

function osBadge(os) {
  return { debian: 'bg-blue-100 text-blue-700', ubuntu: 'bg-orange-100 text-orange-700', suse: 'bg-green-100 text-green-700' }[os] ?? 'bg-gray-100 text-gray-500'
}

onMounted(loadSummary)
</script>
