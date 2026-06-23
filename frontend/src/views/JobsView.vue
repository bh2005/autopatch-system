<template>
  <div>
    <!-- Header -->
    <div class="flex items-center justify-between mb-4">
      <h1 class="text-xl font-bold text-gray-900 dark:text-white">
        Jobs
        <span class="ml-2 text-sm font-normal text-gray-400 dark:text-slate-500">
          {{ filtered.length }}<template v-if="filtered.length !== jobs.jobs.length"> / {{ jobs.jobs.length }}</template>
        </span>
      </h1>
      <div v-if="!auth.isViewer" class="flex gap-2">
        <button class="btn-ghost" @click="dryrunModal.open = true">Dry-Run</button>
        <button class="btn-primary" @click="openNewJob">+ Neuer Job</button>
      </div>
    </div>

    <!-- Filter bar -->
    <div class="flex flex-wrap items-center gap-2 mb-3">
      <div class="relative">
        <svg class="absolute left-2.5 top-2 w-4 h-4 text-gray-400 pointer-events-none" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z"/>
        </svg>
        <input v-model="search" class="input pl-8 py-1.5 text-sm w-52" placeholder="Name, Ziel, Benutzer…"/>
      </div>
      <div class="flex gap-1 flex-wrap">
        <button
          class="filter-pill"
          :class="filterStatus === null ? 'filter-pill-active' : 'filter-pill-off'"
          @click="filterStatus = null"
        >Alle</button>
        <button
          v-for="s in STATUS_OPTIONS" :key="s.value"
          class="filter-pill"
          :class="filterStatus === s.value ? s.cls + ' !text-xs' : 'filter-pill-off'"
          @click="filterStatus = filterStatus === s.value ? null : s.value"
        >{{ s.label }}</button>
      </div>
    </div>

    <!-- Table -->
    <div class="bg-white dark:bg-slate-800 rounded-xl ring-1 ring-gray-200 dark:ring-slate-700 overflow-hidden mb-4">
      <table class="w-full text-left">
        <thead>
          <tr class="text-[11px] uppercase tracking-wide text-gray-400 dark:text-slate-500 border-b border-gray-100 dark:border-slate-700">
            <th class="th">#</th>
            <th class="th">Name</th>
            <th class="th">Ziel</th>
            <th class="th">Ausgelöst von</th>
            <th class="th">Status</th>
            <th class="th">Erstellt</th>
            <th class="th">Abgeschlossen</th>
            <th v-if="auth.isAdmin" class="th w-24"></th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="j in filtered"
            :key="j.id"
            class="border-t border-gray-50 dark:border-slate-700/60 hover:bg-gray-50 dark:hover:bg-slate-700/40 cursor-pointer group"
            @click="selectJob(j)"
          >
            <td class="td font-mono text-xs text-gray-400 dark:text-slate-500">{{ j.id }}</td>
            <td class="td font-medium text-gray-800 dark:text-slate-100 max-w-[14rem]">
              <div class="flex items-center gap-1.5 truncate">
                <span class="truncate">{{ j.name }}</span>
                <span v-if="j.job_type === 'cve_check'" class="flex-shrink-0 text-[9px] font-semibold px-1.5 py-0.5 rounded bg-purple-100 text-purple-700 dark:bg-purple-900/40 dark:text-purple-300 uppercase tracking-wide">CVE</span>
              </div>
              <div v-if="j.playbook_id && j.job_type !== 'cve_check'" class="text-[10px] text-ks-500 dark:text-ks-400 truncate">
                &#9654; {{ playbookMap[j.playbook_id] ?? `Playbook #${j.playbook_id}` }}
              </div>
            </td>
            <td class="td text-gray-500 dark:text-slate-400 text-xs">
              {{ j.target_type }}<template v-if="j.target_value"> / {{ j.target_value }}</template>
            </td>
            <td class="td text-gray-500 dark:text-slate-400 text-xs">{{ j.triggered_by ?? '—' }}</td>
            <td class="td">
              <span class="inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium" :class="statusClass(j.status)">
                {{ j.status }}
              </span>
            </td>
            <td class="td text-xs text-gray-400 dark:text-slate-500 whitespace-nowrap">{{ fmtDate(j.created_at) }}</td>
            <td class="td text-xs text-gray-400 dark:text-slate-500 whitespace-nowrap">
              {{ j.finished_at ? fmtDate(j.finished_at) : '—' }}
            </td>
            <td v-if="auth.isAdmin" class="td w-24" @click.stop>
              <div class="flex gap-1 opacity-0 group-hover:opacity-100 transition-opacity justify-end">
                <button
                  class="p-1 rounded text-gray-400 hover:text-ks-600 dark:hover:text-ks-300 hover:bg-gray-100 dark:hover:bg-slate-700"
                  title="Log anzeigen"
                  @click.stop="openLog(j)"
                >
                  <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                      d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z"/>
                  </svg>
                </button>
                <button
                  v-if="j.status === 'running' || j.status === 'pending'"
                  class="p-1 rounded text-gray-400 hover:text-red-600 dark:hover:text-red-400 hover:bg-red-50 dark:hover:bg-red-900/20"
                  title="Job abbrechen"
                  @click.stop="cancelJob(j)"
                >
                  <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                      d="M21 12a9 9 0 11-18 0 9 9 0 0118 0zM9 10a1 1 0 011-1h4a1 1 0 011 1v4a1 1 0 01-1 1h-4a1 1 0 01-1-1v-4z"/>
                  </svg>
                </button>
                <button
                  v-if="j.status === 'success' && j.job_type === 'patch'"
                  class="p-1 rounded text-gray-400 hover:text-purple-600 dark:hover:text-purple-400 hover:bg-purple-50 dark:hover:bg-purple-900/20"
                  title="Paket-Diff anzeigen"
                  @click.stop="showDiff(j)"
                >
                  <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                      d="M4 6h16M4 10h16M4 14h16M4 18h16"/>
                  </svg>
                </button>
                <button
                  v-if="j.status !== 'running' && j.status !== 'pending'"
                  class="p-1 rounded text-gray-400 hover:text-green-600 dark:hover:text-green-400 hover:bg-green-50 dark:hover:bg-green-900/20"
                  title="Erneut ausführen"
                  @click.stop="rerunJob(j)"
                >
                  <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                      d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15"/>
                  </svg>
                </button>
                <button
                  class="p-1 rounded text-gray-400 hover:text-ks-600 dark:hover:text-ks-300 hover:bg-gray-100 dark:hover:bg-slate-700"
                  title="Umbenennen"
                  @click.stop="openRename(j)"
                >
                  <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                      d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z"/>
                  </svg>
                </button>
                <button
                  class="p-1 rounded text-gray-400 hover:text-red-600 dark:hover:text-red-400 hover:bg-red-50 dark:hover:bg-red-900/20"
                  :title="j.status === 'running' || j.status === 'pending' ? 'Löschen (Job läuft noch — erzwingen?)' : 'Löschen'"
                  @click.stop="removeJob(j)"
                >
                  <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                      d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16"/>
                  </svg>
                </button>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
      <div v-if="!filtered.length" class="text-gray-400 dark:text-slate-500 text-sm px-4 py-6 text-center">
        {{ jobs.jobs.length ? 'Kein Job entspricht dem Filter.' : 'Noch keine Jobs vorhanden.' }}
      </div>
    </div>

    <!-- Log Modal -->
    <div v-if="logModal.open" class="fixed inset-0 bg-gray-900/70 flex items-center justify-center z-50 px-4" @click.self="logModal.open = false">
      <div class="bg-white dark:bg-slate-800 rounded-2xl shadow-2xl ring-1 ring-gray-200 dark:ring-slate-700 w-full max-w-4xl max-h-[80vh] flex flex-col">
        <div class="flex items-center justify-between px-5 py-3 border-b border-gray-100 dark:border-slate-700 flex-shrink-0">
          <span class="text-sm font-semibold text-ks-600 dark:text-ks-300">
            Log — Job #{{ logModal.jobId }} <span class="text-gray-400 dark:text-slate-500 font-normal">{{ logModal.jobName }}</span>
          </span>
          <button class="text-xs text-gray-400 hover:text-gray-600 dark:hover:text-slate-300 px-2 py-1 rounded hover:bg-gray-100 dark:hover:bg-slate-700" @click="logModal.open = false">✕</button>
        </div>
        <div class="overflow-auto flex-1 p-4">
          <div v-if="logModal.loading" class="text-sm text-gray-400 dark:text-slate-500 animate-pulse py-4 text-center">Lade Log…</div>
          <div v-else-if="!logModal.text" class="text-sm text-gray-400 dark:text-slate-500 py-4 text-center">Kein Log vorhanden.</div>
          <PatchLog v-else :lines="logModal.text.split('\n')" />
        </div>
      </div>
    </div>

    <!-- Paket-Diff Panel -->
    <div v-if="diffPanel.open" class="bg-white dark:bg-slate-800 rounded-xl ring-1 ring-gray-200 dark:ring-slate-700 p-4 mb-4">
      <div class="flex items-center justify-between mb-3">
        <span class="text-sm font-semibold text-gray-700 dark:text-slate-200">
          Paket-Diff — {{ diffPanel.hostname }}
          <span v-if="diffPanel.loading" class="ml-2 text-xs text-gray-400 animate-pulse">Laden…</span>
        </span>
        <button class="text-xs text-gray-400 hover:text-gray-600 dark:hover:text-slate-300" @click="diffPanel.open = false">✕</button>
      </div>
      <div v-if="!diffPanel.loading && diffPanel.diffs.length === 0" class="text-sm text-gray-400 dark:text-slate-500">Keine Diff-Daten vorhanden.</div>
      <div v-for="entry in diffPanel.diffs" :key="entry.job_id" class="mb-4">
        <div class="text-xs font-semibold text-gray-500 dark:text-slate-400 mb-1">{{ entry.job_name }} · {{ fmtDate(entry.finished_at) }} — {{ entry.diff.length }} Änderungen</div>
        <table class="w-full text-xs font-mono border-collapse">
          <thead><tr class="text-gray-400 dark:text-slate-500 text-left"><th class="pr-4 pb-0.5">Paket</th><th class="pr-4">Von</th><th class="pr-4">Auf</th><th>Aktion</th></tr></thead>
          <tbody>
            <tr v-for="d in entry.diff" :key="d.pkg" class="border-t border-gray-100 dark:border-slate-700/50">
              <td class="py-0.5 pr-4 text-gray-800 dark:text-slate-200">{{ d.pkg }}</td>
              <td class="py-0.5 pr-4 text-gray-400 dark:text-slate-500">{{ d.from ?? '—' }}</td>
              <td class="py-0.5 pr-4 text-green-600 dark:text-green-400">{{ d.to ?? '—' }}</td>
              <td class="py-0.5">
                <span class="px-1 rounded text-[10px]"
                  :class="d.action === 'upgraded' ? 'bg-blue-100 text-blue-700' : d.action === 'added' ? 'bg-green-100 text-green-700' : 'bg-red-100 text-red-700'">
                  {{ d.action }}
                </span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- Dry-Run-Log Panel -->
    <div v-if="dryrun.runId" class="bg-white dark:bg-slate-800 rounded-xl ring-1 ring-gray-200 dark:ring-slate-700 p-4">
      <div class="flex items-center justify-between mb-2">
        <span class="text-sm font-semibold text-yellow-600 dark:text-yellow-400">
          Dry-Run
          <span v-if="dryrun.running" class="ml-2 text-xs text-gray-400 animate-pulse">läuft…</span>
          <span v-else class="ml-2 text-xs" :class="dryrun.rc === 0 ? 'text-green-600 dark:text-green-400' : 'text-red-600 dark:text-red-400'">
            {{ dryrun.rc === 0 ? '✓ fertig' : '✗ Fehler' }}
          </span>
        </span>
        <button class="text-xs text-gray-400 hover:text-gray-600 dark:hover:text-slate-300" @click="dryrun.runId = null">✕</button>
      </div>
      <PatchLog :lines="dryrun.lines" />
    </div>

    <!-- Rename Modal -->
    <div v-if="renameModal.open" class="fixed inset-0 bg-gray-900/60 flex items-center justify-center z-50 px-4">
      <div class="bg-white dark:bg-slate-800 rounded-2xl shadow-2xl ring-1 ring-gray-200 dark:ring-slate-700 p-6 w-full max-w-sm">
        <h2 class="text-lg font-bold text-ks-600 dark:text-ks-300 mb-4">Job umbenennen</h2>
        <input
          ref="renameInput"
          v-model="renameModal.name"
          class="input w-full"
          placeholder="Job-Name"
          @keydown.enter="saveRename"
          @keydown.esc="renameModal.open = false"
        />
        <div v-if="renameModal.error" class="mt-2 text-sm text-red-600 dark:text-red-400">{{ renameModal.error }}</div>
        <div class="flex gap-3 mt-5 justify-end">
          <button class="btn-ghost" @click="renameModal.open = false">Abbrechen</button>
          <button class="btn-primary" :disabled="!renameModal.name.trim()" @click="saveRename">Speichern</button>
        </div>
      </div>
    </div>

    <!-- New Job Modal -->
    <div v-if="modal.open" class="fixed inset-0 bg-gray-900/60 flex items-center justify-center z-50 px-4">
      <div class="bg-white dark:bg-slate-800 rounded-2xl shadow-2xl ring-1 ring-gray-200 dark:ring-slate-700 p-6 w-full max-w-md">
        <h2 class="text-lg font-bold text-ks-600 dark:text-ks-300 mb-4">Neuer Patch-Job</h2>
        <JobTargetForm :modelValue="form" @update:modelValue="Object.assign(form, $event)" :groups="groups" :hosts="hosts" :playbooks="playbooks" />
        <div class="flex gap-3 mt-5 justify-end">
          <button class="btn-ghost" @click="modal.open = false">Abbrechen</button>
          <button class="btn-primary" @click="runJob">Jetzt ausführen</button>
        </div>
      </div>
    </div>

    <!-- Dry-Run Modal -->
    <div v-if="dryrunModal.open" class="fixed inset-0 bg-gray-900/60 flex items-center justify-center z-50 px-4">
      <div class="bg-white dark:bg-slate-800 rounded-2xl shadow-2xl ring-1 ring-gray-200 dark:ring-slate-700 p-6 w-full max-w-md">
        <h2 class="text-lg font-bold text-ks-600 dark:text-ks-300 mb-1">Dry-Run</h2>
        <p class="text-sm text-gray-500 dark:text-slate-400 mb-4">Prüft verfügbare Updates – installiert nichts.</p>
        <JobTargetForm :modelValue="dryrunForm" @update:modelValue="Object.assign(dryrunForm, $event)" :groups="groups" :hosts="hosts" :playbooks="playbooks" :no-job-type="true" />
        <div class="flex gap-3 mt-5 justify-end">
          <button class="btn-ghost" @click="dryrunModal.open = false">Abbrechen</button>
          <button class="btn-primary" @click="startDryrun">Dry-Run starten</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { reactive, ref, computed, nextTick, onMounted, onUnmounted } from 'vue'
import PatchLog      from '../components/PatchLog.vue'
import JobTargetForm from '../components/JobTargetForm.vue'
import { useJobsStore } from '../stores/jobs.js'
import { useAuthStore } from '../stores/auth.js'
import { useWsStore }   from '../stores/ws.js'
import { hostsApi, jobsApi, playbooksApi, complianceApi } from '../api/index.js'

const auth      = useAuthStore()
const jobs      = useJobsStore()
const ws        = useWsStore()
const groups    = ref([])
const hosts     = ref([])
const playbooks = ref([])
const search       = ref('')
const filterStatus = ref(null)
const modal        = reactive({ open: false })
const dryrunModal  = reactive({ open: false })
const renameModal  = reactive({ open: false, jobId: null, name: '', error: '' })
const renameInput  = ref(null)
const form         = reactive({ name: '', job_type: 'patch', scan_method: 'osv', target_type: 'all', target_value: '', playbook_id: null })
const dryrunForm   = reactive({ name: 'Dry-Run', job_type: 'patch', scan_method: 'osv', target_type: 'all', target_value: '', playbook_id: null })
const dryrun       = reactive({ runId: null, running: false, lines: [], rc: null })
const diffPanel    = reactive({ open: false, hostId: null, hostname: '', diffs: [], loading: false })
const logModal     = reactive({ open: false, jobId: null, jobName: '', text: '', loading: false })

const STATUS_OPTIONS = [
  { value: 'running', label: 'Läuft',    cls: 'bg-blue-100 text-blue-700'   },
  { value: 'pending', label: 'Ausstehend', cls: 'bg-gray-100 text-gray-600' },
  { value: 'success', label: 'Erfolg',   cls: 'bg-green-100 text-green-700' },
  { value: 'partial', label: 'Teilweise', cls: 'bg-yellow-100 text-yellow-700' },
  { value: 'failed',  label: 'Fehler',   cls: 'bg-red-100 text-red-700'     },
]

const playbookMap = computed(() => Object.fromEntries(playbooks.value.map(p => [p.id, p.name])))

const filtered = computed(() => {
  const q = search.value.toLowerCase()
  return jobs.jobs.filter(j => {
    if (filterStatus.value && j.status !== filterStatus.value) return false
    if (!q) return true
    return (
      j.name?.toLowerCase().includes(q) ||
      j.target_type?.toLowerCase().includes(q) ||
      j.target_value?.toLowerCase().includes(q) ||
      j.triggered_by?.toLowerCase().includes(q)
    )
  })
})

function statusClass(status) {
  return {
    pending: 'bg-gray-100 text-gray-600 dark:bg-slate-700 dark:text-slate-300',
    running: 'bg-blue-100 text-blue-700 dark:bg-blue-900/50 dark:text-blue-300 animate-pulse',
    success: 'bg-green-100 text-green-700 dark:bg-green-900/50 dark:text-green-300',
    failed:  'bg-red-100 text-red-700 dark:bg-red-900/50 dark:text-red-300',
    partial: 'bg-yellow-100 text-yellow-700 dark:bg-yellow-900/50 dark:text-yellow-300',
  }[status] ?? 'bg-gray-100 text-gray-600 dark:bg-slate-700 dark:text-slate-300'
}

function fmtDate(iso) {
  return new Date(iso).toLocaleString('de-DE', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' })
}

function openNewJob() {
  Object.assign(form, { name: '', job_type: 'patch', scan_method: 'osv', target_type: 'all', target_value: '', playbook_id: null })
  modal.open = true
}

function selectJob(job) { openLog(job) }

async function openLog(job) {
  logModal.jobId   = job.id
  logModal.jobName = job.name
  logModal.text    = ''
  logModal.loading = true
  logModal.open    = true
  try {
    const { data } = await jobsApi.get(job.id)
    const first = data.results?.find(r => r.ansible_log) ?? null
    logModal.text = first?.ansible_log ?? ''
  } finally {
    logModal.loading = false
  }
}

function openRename(job) {
  renameModal.jobId = job.id
  renameModal.name  = job.name
  renameModal.error = ''
  renameModal.open  = true
  nextTick(() => renameInput.value?.select())
}

async function saveRename() {
  const name = renameModal.name.trim()
  if (!name) return
  try {
    await jobsApi.update(renameModal.jobId, { name })
    const j = jobs.jobs.find(j => j.id === renameModal.jobId)
    if (j) j.name = name
    renameModal.open = false
  } catch (e) {
    renameModal.error = e.response?.data?.message ?? e.response?.data?.detail ?? 'Fehler beim Umbenennen'
  }
}

async function removeJob(job) {
  const isActive = job.status === 'running' || job.status === 'pending'
  const msg = isActive
    ? `Job #${job.id} „${job.name}" ist noch aktiv (${job.status}).\n\nTrotzdem erzwungen löschen? Das Ansible-Prozess läuft möglicherweise noch.`
    : `Job #${job.id} „${job.name}" löschen?\n\nDas zugehörige Log wird ebenfalls entfernt.`
  if (!confirm(msg)) return
  try {
    await jobsApi.remove(job.id, isActive)
    jobs.jobs = jobs.jobs.filter(j => j.id !== job.id)
    if (jobs.activeLog.jobId === job.id) jobs.activeLog.jobId = null
  } catch (e) {
    const reason = e.response?.data?.message ?? e.response?.data?.detail ?? 'Löschen fehlgeschlagen'
    alert(reason)
  }
}

async function showDiff(job) {
  const { data: jobDetail } = await jobsApi.get(job.id)
  const hostIds = [...new Set((jobDetail.results ?? []).map(r => r.host_id))]
  if (!hostIds.length) return
  diffPanel.hostId   = hostIds[0]
  diffPanel.hostname = (jobDetail.results[0]?.hostname ?? `Host #${hostIds[0]}`)
  diffPanel.open     = true
  diffPanel.loading  = true
  diffPanel.diffs    = []
  try {
    const { data } = await complianceApi.hostDiffs(hostIds[0])
    diffPanel.diffs = data
  } finally {
    diffPanel.loading = false
  }
}

async function cancelJob(job) {
  if (!confirm(`Job #${job.id} „${job.name}" abbrechen?`)) return
  try {
    await jobsApi.cancel(job.id)
    const j = jobs.jobs.find(j => j.id === job.id)
    if (j) j.status = 'failed'
  } catch (e) {
    alert(e.response?.data?.detail ?? 'Abbrechen fehlgeschlagen')
  }
}

async function rerunJob(job) {
  const payload = {
    name:         `${job.name} (Wiederholung)`,
    job_type:     job.job_type,
    scan_method:  job.scan_method ?? 'osv',
    target_type:  job.target_type,
    target_value: job.target_value ?? null,
    playbook_id:  job.playbook_id ?? null,
  }
  try {
    const jobId = await jobs.create(payload)
    jobs.watchJob(jobId)
  } catch (e) {
    alert(e.response?.data?.detail ?? `Fehler beim Starten: ${e.message}`)
  }
}

async function runJob() {
  const methodLabel = form.scan_method === 'trivy' ? 'Trivy' : 'OSV'
  const payload = {
    name:         form.name || `${form.job_type === 'cve_check' ? `CVE-Check (${methodLabel})` : 'Job'} ${new Date().toLocaleString('de-DE')}`,
    job_type:     form.job_type,
    scan_method:  form.job_type === 'cve_check' ? form.scan_method : 'osv',
    target_type:  form.target_type,
    target_value: form.target_type !== 'all' ? form.target_value : null,
    playbook_id:  form.job_type === 'cve_check' ? null : (form.playbook_id ?? null),
  }
  const jobId = await jobs.create(payload)
  jobs.watchJob(jobId)
  modal.open = false
}

async function startDryrun() {
  const payload = {
    name:         dryrunForm.name,
    target_type:  dryrunForm.target_type,
    target_value: dryrunForm.target_type !== 'all' ? dryrunForm.target_value : null,
  }
  const { data } = await jobsApi.dryrun(payload)
  dryrun.runId   = data.run_id
  dryrun.running = true
  dryrun.lines   = []
  dryrun.rc      = null
  dryrunModal.open = false
}

let unsubLog, unsubDone
onMounted(async () => {
  jobs.fetchAll()
  const [groupsRes, hostsRes, playbooksRes] = await Promise.all([hostsApi.listGroups(), hostsApi.list(), playbooksApi.list()])
  groups.value    = groupsRes.data
  hosts.value     = hostsRes.data
  playbooks.value = playbooksRes.data

  unsubLog  = ws.on('dryrun_log',  (msg) => {
    if (msg.run_id === dryrun.runId) dryrun.lines.push(msg.line)
  })
  unsubDone = ws.on('dryrun_done', (msg) => {
    if (msg.run_id === dryrun.runId) { dryrun.running = false; dryrun.rc = msg.rc }
  })
})
onUnmounted(() => { unsubLog?.(); unsubDone?.() })
</script>

<style scoped>
.th { @apply px-3 py-2; }
.td { @apply px-3 py-2 text-sm; }
.filter-pill        { @apply px-2.5 py-0.5 rounded-full text-xs font-medium transition-colors cursor-pointer; }
.filter-pill-active { @apply bg-ks-600 text-white; }
.filter-pill-off    { @apply bg-gray-100 text-gray-600 hover:bg-gray-200 dark:bg-slate-700 dark:text-slate-300 dark:hover:bg-slate-600; }
</style>
