<template>
  <Teleport to="body">
    <Transition name="fade">
      <div
        v-if="show"
        class="fixed inset-0 bg-gray-900/60 flex items-center justify-center z-50 px-4"
        @click.self="$emit('close')"
      >
        <div class="bg-white dark:bg-slate-800 rounded-2xl shadow-2xl ring-1 ring-gray-200 dark:ring-slate-700 w-full max-w-2xl max-h-[82vh] flex flex-col">

          <!-- Header -->
          <div class="flex items-center justify-between px-5 py-4 border-b border-gray-200 dark:border-slate-700 flex-shrink-0">
            <div>
              <h2 class="text-base font-bold text-gray-800 dark:text-gray-100">
                CVE-Check — {{ host?.hostname }}
              </h2>
              <div v-if="result" class="text-xs text-gray-400 mt-0.5">
                {{ result.ecosystem === 'trivy' ? 'Trivy rootfs scan' : result.ecosystem }}
                · {{ result.total_packages }} Pakete · {{ fmtDate(result.checked_at) }}
              </div>
            </div>
            <button
              @click="$emit('close')"
              class="text-gray-400 hover:text-gray-600 dark:hover:text-gray-200 p-1.5 rounded hover:bg-gray-100 dark:hover:bg-slate-700"
            >
              <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"/>
              </svg>
            </button>
          </div>

          <!-- Body -->
          <div class="flex-1 overflow-y-auto p-5">

            <!-- Loading -->
            <div v-if="loading" class="flex flex-col items-center py-14 gap-3 text-gray-400">
              <div class="w-8 h-8 border-2 border-ks-500 border-t-transparent rounded-full animate-spin"></div>
              <div class="text-sm">
                <template v-if="scanMethod === 'trivy'">Trivy-Scan läuft… (kann einige Minuten dauern)</template>
                <template v-else>CVE-Check läuft… SSH-Verbindung + OSV API…</template>
              </div>
            </div>

            <!-- Error -->
            <div v-else-if="error" class="rounded-lg bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 p-4 text-sm text-red-700 dark:text-red-300">
              {{ error }}
            </div>

            <!-- Result -->
            <template v-if="result && !loading">
              <!-- Severity counter row -->
              <div class="grid grid-cols-4 gap-3 mb-5">
                <div
                  v-for="s in severityCards"
                  :key="s.key"
                  class="rounded-xl p-3 text-center"
                  :class="result[s.count] ? s.activeBg : 'bg-gray-50 dark:bg-slate-700/40'"
                >
                  <div class="text-2xl font-bold" :class="result[s.count] ? s.color : 'text-gray-300 dark:text-slate-500'">
                    {{ result[s.count] }}
                  </div>
                  <div class="text-xs font-semibold uppercase tracking-wider mt-0.5" :class="result[s.count] ? s.color : 'text-gray-400'">
                    {{ s.label }}
                  </div>
                </div>
              </div>

              <!-- No CVEs found -->
              <div v-if="!result.findings?.length" class="text-center py-10">
                <div class="text-3xl mb-2">✓</div>
                <div class="text-green-600 dark:text-green-400 font-semibold">Keine bekannten CVEs gefunden</div>
                <div class="text-xs text-gray-400 mt-1">
                  {{ result.total_packages }} Pakete geprüft via {{ result.ecosystem === 'trivy' ? 'Trivy' : 'OSV.dev' }}.
                </div>
              </div>

              <!-- CVE list -->
              <div v-else>
                <!-- Severity filter -->
                <div class="flex gap-1.5 mb-3 flex-wrap">
                  <button
                    v-for="s in severityFilters"
                    :key="s.value"
                    @click="filterSev = filterSev === s.value ? null : s.value"
                    class="text-xs px-2.5 py-1 rounded-full border transition-colors"
                    :class="filterSev === s.value ? s.activeClass : 'border-gray-200 dark:border-slate-600 text-gray-500 dark:text-gray-400 hover:border-gray-300'"
                  >{{ s.label }} ({{ countFor(s.value) }})</button>
                </div>

                <div class="space-y-1.5">
                  <div
                    v-for="f in filteredFindings"
                    :key="f.osv_id + f.package"
                    class="rounded-lg border px-3 py-2.5 flex items-start gap-3"
                    :class="rowBorder(f.severity)"
                  >
                    <span class="badge text-xs mt-0.5 flex-shrink-0" :class="severityBadge(f.severity)">{{ f.severity }}</span>
                    <div class="flex-1 min-w-0">
                      <div class="flex items-center gap-2 flex-wrap">
                        <span class="font-semibold text-xs text-gray-700 dark:text-gray-200">{{ f.cve_id || f.osv_id }}</span>
                        <span class="text-xs text-gray-400">{{ f.package }} {{ f.version }}</span>
                        <span v-if="f.fixed_version" class="text-xs text-green-600 dark:text-green-400">fix: {{ f.fixed_version }}</span>
                      </div>
                      <div class="text-xs text-gray-500 dark:text-gray-400 mt-0.5 line-clamp-2">{{ f.summary }}</div>
                    </div>
                    <a
                      v-if="f.cve_id?.startsWith('CVE-')"
                      :href="`https://www.cve.org/CVERecord?id=${f.cve_id}`"
                      target="_blank"
                      class="text-ks-600 dark:text-ks-300 hover:underline text-xs flex-shrink-0 mt-0.5"
                      title="CVE-Eintrag öffnen"
                    >↗</a>
                  </div>
                </div>
              </div>
            </template>

            <!-- Unsupported OS -->
            <div v-else-if="unsupported && !loading" class="text-center py-10 text-gray-400">
              <div class="text-2xl mb-2">⚠</div>
              <div class="text-sm">CVE-Check für diesen OS-Typ noch nicht unterstützt.</div>
              <div class="text-xs mt-1">Unterstützt: Debian 10–13, Ubuntu 18.04–24.04</div>
            </div>

            <!-- Empty state -->
            <div v-else-if="!loading && !error" class="text-center py-14">
              <div class="text-gray-400 text-sm mb-4">Noch kein CVE-Check für diesen Host durchgeführt.</div>
              <div class="flex justify-center gap-2 mb-4">
                <MethodToggle v-model="scanMethod" />
              </div>
              <button class="btn-primary" @click="runCheck">
                {{ scanMethod === 'trivy' ? 'Trivy-Scan starten' : 'CVE-Check starten' }}
              </button>
            </div>

            <!-- Scan History -->
            <div v-if="history.length > 1 && !loading" class="mt-5">
              <div class="text-xs font-semibold text-gray-400 dark:text-slate-500 uppercase tracking-wide mb-1.5">Scan-Verlauf</div>
              <div class="divide-y divide-gray-100 dark:divide-slate-700 rounded-lg border border-gray-100 dark:border-slate-700 overflow-hidden">
                <div
                  v-for="h in history"
                  :key="h.id"
                  class="flex items-center gap-3 px-3 py-1.5 text-xs"
                  :class="h.id === result?.id ? 'bg-ks-50 dark:bg-ks-900/20' : 'bg-white dark:bg-slate-800'"
                >
                  <span class="text-gray-400 dark:text-slate-500 w-28 flex-shrink-0">{{ fmtDate(h.checked_at) }}</span>
                  <span class="text-gray-500 dark:text-slate-400 flex-1 truncate">{{ h.ecosystem === 'trivy' ? 'Trivy' : h.ecosystem }}</span>
                  <span v-if="h.critical_count" class="font-semibold text-red-600">{{ h.critical_count }}C</span>
                  <span v-if="h.high_count"     class="font-semibold text-orange-500">{{ h.high_count }}H</span>
                  <span v-if="h.medium_count"   class="text-yellow-600">{{ h.medium_count }}M</span>
                  <span v-if="!h.critical_count && !h.high_count && !h.medium_count && !h.low_count" class="text-green-600">✓</span>
                </div>
              </div>
            </div>
          </div>

          <!-- Footer -->
          <div class="px-5 py-3 border-t border-gray-100 dark:border-slate-700 flex items-center justify-between flex-shrink-0">
            <span class="text-xs text-gray-400">
              <template v-if="result?.ecosystem === 'trivy'">
                Scan via <span class="text-ks-600 dark:text-ks-300">Trivy</span>
              </template>
              <template v-else>
                Daten via <a href="https://osv.dev" target="_blank" class="hover:underline text-ks-600 dark:text-ks-300">OSV.dev</a>
              </template>
            </span>
            <div class="flex items-center gap-2">
              <template v-if="result && !loading && result.findings?.length">
                <button @click="downloadCSV" class="btn-ghost text-xs">↓ CSV</button>
                <button @click="downloadJSON" class="btn-ghost text-xs">↓ JSON</button>
              </template>
              <MethodToggle v-if="!loading" v-model="scanMethod" />
              <button v-if="result && !loading" @click="runCheck" class="btn-ghost text-xs">Neu prüfen</button>
            </div>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<script setup>
import { ref, watch, computed, defineComponent, h } from 'vue'
import { cveApi } from '../api/index.js'

// Inline toggle component — no extra file needed
const MethodToggle = defineComponent({
  props: { modelValue: String },
  emits: ['update:modelValue'],
  setup(props, { emit }) {
    return () => h('div', { class: 'flex rounded-lg border border-gray-200 dark:border-slate-600 overflow-hidden text-xs' }, [
      h('button', {
        class: `px-2.5 py-1 transition-colors ${props.modelValue === 'osv' ? 'bg-ks-600 text-white' : 'text-gray-500 dark:text-slate-400 hover:bg-gray-50 dark:hover:bg-slate-700'}`,
        onClick: () => emit('update:modelValue', 'osv'),
      }, 'OSV.dev'),
      h('button', {
        class: `px-2.5 py-1 transition-colors border-l border-gray-200 dark:border-slate-600 ${props.modelValue === 'trivy' ? 'bg-ks-600 text-white' : 'text-gray-500 dark:text-slate-400 hover:bg-gray-50 dark:hover:bg-slate-700'}`,
        onClick: () => emit('update:modelValue', 'trivy'),
      }, 'Trivy'),
    ])
  },
})

const props = defineProps({
  show:          { type: Boolean, default: false },
  host:          { type: Object, default: null },
  initialResult: { type: Object, default: null },
})
const emit = defineEmits(['close', 'checked'])

const loading     = ref(false)
const error       = ref(null)
const result      = ref(null)
const unsupported = ref(false)
const filterSev   = ref(null)
const scanMethod  = ref('osv')
const history     = ref([])

const severityCards = [
  { key: 'critical', count: 'critical_count', label: 'Critical', color: 'text-red-600',    activeBg: 'bg-red-50 dark:bg-red-900/20' },
  { key: 'high',     count: 'high_count',     label: 'High',     color: 'text-orange-500', activeBg: 'bg-orange-50 dark:bg-orange-900/20' },
  { key: 'medium',   count: 'medium_count',   label: 'Medium',   color: 'text-yellow-600', activeBg: 'bg-yellow-50 dark:bg-yellow-900/20' },
  { key: 'low',      count: 'low_count',      label: 'Low',      color: 'text-gray-500',   activeBg: 'bg-gray-100 dark:bg-slate-700' },
]

const severityFilters = [
  { value: 'CRITICAL', label: 'Critical', activeClass: 'bg-red-100 text-red-700 border-red-300' },
  { value: 'HIGH',     label: 'High',     activeClass: 'bg-orange-100 text-orange-700 border-orange-300' },
  { value: 'MEDIUM',   label: 'Medium',   activeClass: 'bg-yellow-100 text-yellow-700 border-yellow-300' },
  { value: 'LOW',      label: 'Low',      activeClass: 'bg-gray-200 text-gray-600 border-gray-300' },
  { value: 'UNIMPORTANT', label: 'Unimportant (Debian)', activeClass: 'bg-gray-200 text-gray-500 border-gray-300' },
]

const filteredFindings = computed(() => {
  const f = result.value?.findings ?? []
  return filterSev.value ? f.filter(x => x.severity === filterSev.value) : f
})

function countFor(sev) {
  return (result.value?.findings ?? []).filter(f => f.severity === sev).length
}

function rowBorder(sev) {
  return {
    CRITICAL: 'border-red-200 dark:border-red-800/50 bg-red-50/30 dark:bg-red-900/10',
    HIGH:     'border-orange-200 dark:border-orange-800/50 bg-orange-50/30 dark:bg-orange-900/10',
    MEDIUM:   'border-yellow-200 dark:border-yellow-800/50',
    LOW:      'border-gray-100 dark:border-slate-700',
  }[sev] ?? 'border-gray-100 dark:border-slate-700'
}

function severityBadge(sev) {
  return {
    CRITICAL: 'bg-red-100 text-red-700',
    HIGH:     'bg-orange-100 text-orange-700',
    MEDIUM:   'bg-yellow-100 text-yellow-700',
    LOW:      'bg-gray-100 text-gray-500',
    UNKNOWN:  'bg-gray-100 text-gray-400',
  }[sev] ?? 'bg-gray-100 text-gray-400'
}

function fmtDate(iso) {
  return new Date(iso).toLocaleString('de-DE')
}

function triggerDownload(blob, filename) {
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url; a.download = filename; a.click()
  URL.revokeObjectURL(url)
}

function downloadCSV() {
  const findings = result.value?.findings ?? []
  const hostname = props.host?.hostname ?? 'host'
  const date = (result.value?.checked_at ?? new Date().toISOString()).slice(0, 10)
  const header = 'Severity,CVE-ID,Package,Version,Fixed Version,Summary'
  const rows = findings.map(f =>
    [f.severity, f.cve_id || f.osv_id, f.package, f.version, f.fixed_version ?? '', `"${(f.summary ?? '').replace(/"/g, '""')}"`].join(',')
  )
  triggerDownload(new Blob([[header, ...rows].join('\n')], { type: 'text/csv' }), `cve-${hostname}-${date}.csv`)
}

function downloadJSON() {
  const hostname = props.host?.hostname ?? 'host'
  const date = (result.value?.checked_at ?? new Date().toISOString()).slice(0, 10)
  const payload = {
    host: hostname,
    ecosystem: result.value?.ecosystem,
    checked_at: result.value?.checked_at,
    total_packages: result.value?.total_packages,
    summary: {
      critical: result.value?.critical_count,
      high: result.value?.high_count,
      medium: result.value?.medium_count,
      low: result.value?.low_count,
    },
    findings: result.value?.findings ?? [],
  }
  triggerDownload(new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' }), `cve-${hostname}-${date}.json`)
}

async function loadHistory() {
  if (!props.host) return
  try {
    const { data } = await cveApi.getHistory(props.host.id)
    history.value = data
  } catch {
    history.value = []
  }
}

async function runCheck() {
  if (!props.host) return
  loading.value = true
  error.value = null
  unsupported.value = false
  try {
    const apiFn = scanMethod.value === 'trivy' ? cveApi.trivy : cveApi.check
    const { data } = await apiFn(props.host.id)
    result.value = data
    if (data.ecosystem === 'unsupported') {
      unsupported.value = true
      result.value = null
    }
    emit('checked', data)
    await loadHistory()
  } catch (e) {
    error.value = e.response?.data?.detail ?? 'Fehler beim CVE-Check'
  } finally {
    loading.value = false
  }
}

watch(
  () => [props.show, props.host],
  async ([show]) => {
    if (!show) return
    error.value = null
    filterSev.value = null
    unsupported.value = false
    history.value = []
    const init = props.initialResult ?? null
    result.value = init

    if (props.host?.id) {
      loadHistory()
    }

    // Summary rows have counts but no findings array — load full data automatically
    if (init && !Array.isArray(init.findings) && props.host?.id) {
      loading.value = true
      try {
        const { data } = await cveApi.getCheck(props.host.id)
        if (data) result.value = data
      } catch {
        // keep summary data, findings just won't be shown
      } finally {
        loading.value = false
      }
    }
  },
  { immediate: true },
)
</script>
