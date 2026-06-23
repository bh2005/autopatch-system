<template>
  <div>
    <h1 class="text-xl font-bold text-gray-900 dark:text-white mb-5">Dashboard</h1>

    <!-- Stat cards -->
    <div class="grid grid-cols-2 lg:grid-cols-4 gap-3 mb-4">
      <div
        v-for="s in stats" :key="s.label"
        class="bg-white dark:bg-slate-800 rounded-xl ring-1 ring-gray-200 dark:ring-slate-700 px-4 py-3 flex items-center gap-3"
      >
        <div class="flex-shrink-0 w-9 h-9 rounded-lg flex items-center justify-center" :class="s.bg">
          <svg class="w-5 h-5" :class="s.color" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.75" :d="s.icon"/>
          </svg>
        </div>
        <div>
          <div class="text-2xl font-bold leading-none" :class="s.color">{{ s.value }}</div>
          <div class="text-xs text-gray-500 dark:text-slate-400 mt-0.5">{{ s.label }}</div>
        </div>
      </div>
    </div>

    <!-- Running jobs alert -->
    <div
      v-if="summary.running_jobs"
      class="mb-4 bg-ks-50 dark:bg-ks-900/40 border border-ks-200 dark:border-ks-700 rounded-xl px-4 py-2.5 flex items-center gap-3"
    >
      <span class="w-2.5 h-2.5 rounded-full bg-ks-500 animate-pulse flex-shrink-0"></span>
      <span class="text-ks-700 dark:text-ks-200 text-sm font-medium">
        {{ summary.running_jobs }} Job{{ summary.running_jobs > 1 ? 's' : '' }} aktiv
      </span>
      <router-link to="/jobs" class="ml-auto text-xs text-ks-500 hover:underline">Jobs ansehen →</router-link>
    </div>

    <!-- Main grid -->
    <div class="grid grid-cols-1 xl:grid-cols-5 gap-4">

      <!-- Recent jobs (3/5 width) -->
      <div class="xl:col-span-3 bg-white dark:bg-slate-800 rounded-xl ring-1 ring-gray-200 dark:ring-slate-700 overflow-hidden">
        <div class="flex items-center justify-between px-4 py-2.5 border-b border-gray-100 dark:border-slate-700">
          <span class="text-sm font-semibold text-gray-800 dark:text-slate-100">Zuletzt ausgeführt</span>
          <router-link to="/jobs" class="text-xs text-ks-500 hover:underline">Alle Jobs →</router-link>
        </div>
        <table class="w-full text-left">
          <thead>
            <tr class="text-[11px] uppercase text-gray-400 dark:text-slate-500 tracking-wide">
              <th class="px-4 py-2">#</th>
              <th class="px-4 py-2">Name</th>
              <th class="px-4 py-2">Ziel</th>
              <th class="px-4 py-2">Status</th>
              <th class="px-4 py-2">Datum</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="j in recentJobs"
              :key="j.id"
              class="border-t border-gray-50 dark:border-slate-700/60 hover:bg-gray-50 dark:hover:bg-slate-700/40 cursor-pointer text-sm"
              @click="$router.push('/jobs')"
            >
              <td class="px-4 py-2 text-gray-400 dark:text-slate-500 font-mono text-xs">{{ j.id }}</td>
              <td class="px-4 py-2 font-medium text-gray-800 dark:text-slate-100 max-w-[10rem] truncate">{{ j.name }}</td>
              <td class="px-4 py-2 text-gray-500 dark:text-slate-400 text-xs">{{ j.target_type }}<template v-if="j.target_value"> / {{ j.target_value }}</template></td>
              <td class="px-4 py-2">
                <span class="inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium" :class="jobStatusClass(j.status)">
                  {{ j.status }}
                </span>
              </td>
              <td class="px-4 py-2 text-xs text-gray-400 dark:text-slate-500 whitespace-nowrap">{{ fmtDate(j.created_at) }}</td>
            </tr>
          </tbody>
        </table>
        <div v-if="!recentJobs.length" class="px-4 py-6 text-sm text-gray-400 dark:text-slate-500 text-center">
          Noch keine Jobs vorhanden.
        </div>
      </div>

      <!-- Hosts needing attention (2/5 width) -->
      <div class="xl:col-span-2 bg-white dark:bg-slate-800 rounded-xl ring-1 ring-gray-200 dark:ring-slate-700 overflow-hidden">
        <div class="flex items-center justify-between px-4 py-2.5 border-b border-gray-100 dark:border-slate-700">
          <span class="text-sm font-semibold text-gray-800 dark:text-slate-100">Handlungsbedarf</span>
          <router-link to="/hosts" class="text-xs text-ks-500 hover:underline">Alle Hosts →</router-link>
        </div>
        <table v-if="attentionHosts.length" class="w-full text-left">
          <tbody>
            <tr
              v-for="h in attentionHosts"
              :key="h.id"
              class="border-t border-gray-50 dark:border-slate-700/60 hover:bg-gray-50 dark:hover:bg-slate-700/40 cursor-pointer text-sm"
              @click="$router.push('/hosts')"
            >
              <td class="px-4 py-2 font-medium text-gray-800 dark:text-slate-100 max-w-[9rem] truncate">{{ h.hostname }}</td>
              <td class="px-4 py-2">
                <span class="inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium" :class="hostStatusClass(h.status)">
                  {{ h.status ?? 'unknown' }}
                </span>
              </td>
              <td class="px-4 py-2 text-xs text-gray-400 dark:text-slate-500 truncate">{{ h.group_name ?? '—' }}</td>
            </tr>
          </tbody>
        </table>
        <div v-else class="px-4 py-6 text-sm text-green-600 dark:text-green-400 text-center flex flex-col items-center gap-1.5">
          <svg class="w-6 h-6 opacity-60" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.75" d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z"/>
          </svg>
          Alle Hosts OK
        </div>
      </div>

    </div>

    <!-- Lynis Hardening Scores -->
    <div class="mt-4 bg-white dark:bg-slate-800 rounded-xl ring-1 ring-gray-200 dark:ring-slate-700 overflow-hidden">
      <div class="flex items-center justify-between px-4 py-2.5 border-b border-gray-100 dark:border-slate-700">
        <span class="text-sm font-semibold text-gray-800 dark:text-slate-100">Lynis Hardening Score</span>
        <router-link to="/lynis" class="text-xs text-ks-500 hover:underline">Details →</router-link>
      </div>
      <div v-if="!lynisSummary.length" class="px-4 py-4 text-xs text-gray-400 dark:text-slate-500 text-center">
        Noch kein Lynis-Audit durchgeführt.
        <router-link to="/lynis" class="text-ks-500 hover:underline ml-1">Audit starten →</router-link>
      </div>
      <div v-else class="px-4 py-3 flex flex-wrap gap-3">
        <div v-for="h in lynisSummary" :key="h.id" class="min-w-[140px] flex-1">
          <div class="text-xs text-gray-500 dark:text-slate-400 truncate">{{ h.hostname }}</div>
          <div class="flex items-center gap-1.5 mt-0.5">
            <div class="flex-1 h-1.5 rounded-full bg-gray-100 dark:bg-slate-700 overflow-hidden">
              <div
                class="h-full rounded-full"
                :class="h.hardening_index >= 80 ? 'bg-green-500' : h.hardening_index >= 60 ? 'bg-yellow-400' : 'bg-red-500'"
                :style="{ width: (h.hardening_index ?? 0) + '%' }"
              ></div>
            </div>
            <span
              class="text-xs font-bold tabular-nums w-5 text-right"
              :class="h.hardening_index >= 80 ? 'text-green-600 dark:text-green-400' : h.hardening_index >= 60 ? 'text-yellow-600 dark:text-yellow-400' : 'text-red-600 dark:text-red-400'"
            >{{ h.hardening_index ?? '–' }}</span>
          </div>
        </div>
      </div>
    </div>

  </div>
</template>

<script setup>
import { onMounted, reactive, computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useHostsStore } from '../stores/hosts.js'
import { useJobsStore }  from '../stores/jobs.js'
import { reportsApi, lynisApi } from '../api/index.js'

const hosts  = useHostsStore()
const jobs   = useJobsStore()
const router = useRouter()
const summary = reactive({ total_hosts: 0, ok: 0, reboot_required: 0, error: 0, running_jobs: 0 })

const IC = {
  server:  'M5 12h14M5 12a2 2 0 01-2-2V6a2 2 0 012-2h14a2 2 0 012 2v4a2 2 0 01-2 2M5 12a2 2 0 00-2 2v4a2 2 0 002 2h14a2 2 0 002-2v-4a2 2 0 00-2-2m-2-4h.01M17 16h.01',
  check:   'M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z',
  reboot:  'M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15',
  error:   'M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z',
}

const stats = computed(() => [
  { label: 'Hosts gesamt',    value: summary.total_hosts,    icon: IC.server,  bg: 'bg-ks-50 dark:bg-ks-900/40',       color: 'text-ks-600 dark:text-ks-300' },
  { label: 'Aktuell',         value: summary.ok,             icon: IC.check,   bg: 'bg-green-50 dark:bg-green-900/30', color: 'text-green-600 dark:text-green-400' },
  { label: 'Reboot nötig',    value: summary.reboot_required, icon: IC.reboot, bg: 'bg-yellow-50 dark:bg-yellow-900/30', color: 'text-yellow-600 dark:text-yellow-400' },
  { label: 'Fehler',          value: summary.error,           icon: IC.error,  bg: 'bg-red-50 dark:bg-red-900/30',     color: 'text-red-600 dark:text-red-400' },
])

const lynisSummary = ref([])

const recentJobs = computed(() => [...jobs.jobs].slice(0, 8))

const attentionHosts = computed(() =>
  hosts.hosts.filter(h => h.status && h.status !== 'ok' && h.status !== 'unknown').slice(0, 8)
)

function jobStatusClass(status) {
  return {
    pending: 'bg-gray-100 text-gray-600 dark:bg-slate-700 dark:text-slate-300',
    running: 'bg-blue-100 text-blue-700 dark:bg-blue-900/50 dark:text-blue-300 animate-pulse',
    success: 'bg-green-100 text-green-700 dark:bg-green-900/50 dark:text-green-300',
    failed:  'bg-red-100 text-red-700 dark:bg-red-900/50 dark:text-red-300',
    partial: 'bg-yellow-100 text-yellow-700 dark:bg-yellow-900/50 dark:text-yellow-300',
  }[status] ?? 'bg-gray-100 text-gray-600 dark:bg-slate-700 dark:text-slate-300'
}

function hostStatusClass(status) {
  return {
    ok:              'bg-green-100 text-green-700 dark:bg-green-900/50 dark:text-green-300',
    reboot_required: 'bg-yellow-100 text-yellow-700 dark:bg-yellow-900/50 dark:text-yellow-300',
    error:           'bg-red-100 text-red-700 dark:bg-red-900/50 dark:text-red-300',
    patching:        'bg-blue-100 text-blue-700 dark:bg-blue-900/50 dark:text-blue-300 animate-pulse',
  }[status] ?? 'bg-gray-100 text-gray-500 dark:bg-slate-700 dark:text-slate-400'
}

function fmtDate(iso) {
  return new Date(iso).toLocaleString('de-DE', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' })
}

onMounted(async () => {
  hosts.fetchAll()
  jobs.fetchAll()
  const { data } = await reportsApi.summary()
  Object.assign(summary, data)
  try {
    const { data: ld } = await lynisApi.summary()
    lynisSummary.value = ld.filter(h => h.hardening_index != null)
  } catch {}
})
</script>
