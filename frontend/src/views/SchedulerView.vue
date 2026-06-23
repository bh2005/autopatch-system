<template>
  <div>
    <div class="flex items-center justify-between mb-5">
      <h1 class="text-xl font-bold">Geplante Jobs</h1>
      <button class="btn-primary" @click="openCreate">+ Neuer Zeitplan</button>
    </div>

    <!-- Cron-Schnellauswahl -->
    <div class="bg-white dark:bg-slate-800 rounded-xl ring-1 ring-gray-200 dark:ring-slate-700 px-4 py-3 mb-4 text-xs text-gray-500 dark:text-slate-400 flex flex-wrap gap-4">
      <span class="font-semibold text-gray-600 dark:text-slate-300">Cron-Beispiele:</span>
      <span
        v-for="ex in examples" :key="ex.expr"
        class="cursor-pointer hover:text-ks-500 dark:hover:text-ks-400"
        @click="form.cron_expr = ex.expr"
      >{{ ex.label }} <code class="text-gray-400 dark:text-slate-500">{{ ex.expr }}</code></span>
    </div>

    <div class="bg-white dark:bg-slate-800 rounded-xl ring-1 ring-gray-200 dark:ring-slate-700 overflow-x-auto">
      <table class="w-full text-left">
        <thead>
          <tr class="text-xs text-gray-400 dark:text-slate-500 uppercase border-b border-gray-100 dark:border-slate-700">
            <th class="py-2.5 px-4">Name</th>
            <th class="py-2.5 px-4">Cron</th>
            <th class="py-2.5 px-4">Ziel</th>
            <th class="py-2.5 px-4">Nächster Lauf</th>
            <th class="py-2.5 px-4">Letzter Lauf</th>
            <th class="py-2.5 px-4">Status</th>
            <th class="py-2.5 px-4">Aktionen</th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="sj in jobs" :key="sj.id"
            class="border-t border-gray-100 dark:border-slate-700 hover:bg-gray-50 dark:hover:bg-slate-700/40 transition-colors"
          >
            <td class="py-2.5 px-4 font-medium text-gray-800 dark:text-slate-100">
              <div class="flex items-center gap-1.5">
                <span>{{ sj.name }}</span>
                <span v-if="sj.job_type === 'cve_check'" class="text-[9px] font-semibold px-1.5 py-0.5 rounded bg-purple-100 text-purple-700 dark:bg-purple-900/40 dark:text-purple-300 uppercase tracking-wide">CVE</span>
              </div>
              <div v-if="sj.playbook_id && sj.job_type !== 'cve_check'" class="text-[10px] text-ks-500 dark:text-ks-400">
                &#9654; {{ playbooks.find(p => p.id === sj.playbook_id)?.name ?? `Playbook #${sj.playbook_id}` }}
              </div>
            </td>
            <td class="py-2.5 px-4 font-mono text-ks-500 dark:text-ks-400 text-xs">{{ sj.cron_expr }}</td>
            <td class="py-2.5 px-4 text-sm text-gray-500 dark:text-slate-400">{{ sj.target_type }} / {{ sj.target_value ?? 'alle' }}</td>
            <td class="py-2.5 px-4 text-xs text-gray-700 dark:text-slate-300">{{ fmtDate(sj.next_run) }}</td>
            <td class="py-2.5 px-4 text-xs text-gray-400 dark:text-slate-500">{{ sj.last_run ? fmtDate(sj.last_run) : '—' }}</td>
            <td class="py-2.5 px-4">
              <span class="badge" :class="sj.enabled
                ? 'bg-green-100 text-green-700 dark:bg-green-900/40 dark:text-green-300'
                : 'bg-gray-100 text-gray-500 dark:bg-slate-700 dark:text-slate-400'">
                {{ sj.enabled ? 'aktiv' : 'pausiert' }}
              </span>
            </td>
            <td class="py-2.5 px-4">
              <div class="flex gap-1 flex-wrap">
                <button class="btn-primary text-xs py-1 px-2" @click="runNow(sj)" title="Sofort ausführen">▶ Jetzt</button>
                <button class="btn-ghost text-xs py-1 px-2" @click="toggle(sj)">
                  {{ sj.enabled ? 'Pause' : 'Aktivieren' }}
                </button>
                <button class="btn-ghost text-xs py-1 px-2" @click="openEdit(sj)">Edit</button>
                <button class="btn-danger text-xs py-1 px-2" @click="remove(sj)">Del</button>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
      <div v-if="!jobs.length" class="text-gray-400 dark:text-slate-500 text-sm p-6 text-center">
        Keine geplanten Jobs vorhanden.
      </div>
    </div>

    <!-- Modal -->
    <div v-if="modal.open" class="fixed inset-0 bg-gray-900/60 flex items-center justify-center z-50 px-4">
      <div class="bg-white dark:bg-slate-800 rounded-2xl shadow-2xl ring-1 ring-gray-200 dark:ring-slate-700 p-6 w-full max-w-md">
        <h2 class="text-lg font-bold text-ks-600 dark:text-ks-300 mb-4">{{ modal.id ? 'Zeitplan bearbeiten' : 'Neuer Zeitplan' }}</h2>
        <div class="space-y-3">
          <div>
            <label class="label">Job-Typ</label>
            <div class="flex rounded-lg border border-gray-200 dark:border-slate-600 overflow-hidden text-sm">
              <button type="button" class="flex-1 py-1.5 transition-colors"
                :class="form.job_type !== 'cve_check' ? 'bg-ks-600 text-white font-medium' : 'text-gray-500 dark:text-slate-400 hover:bg-gray-50 dark:hover:bg-slate-700'"
                @click="form.job_type = 'patch'; form.playbook_id = null">Patching</button>
              <button type="button" class="flex-1 py-1.5 transition-colors border-l border-gray-200 dark:border-slate-600"
                :class="form.job_type === 'cve_check' ? 'bg-ks-600 text-white font-medium' : 'text-gray-500 dark:text-slate-400 hover:bg-gray-50 dark:hover:bg-slate-700'"
                @click="form.job_type = 'cve_check'; form.playbook_id = null">CVE-Check</button>
            </div>
          </div>
          <div v-if="form.job_type === 'cve_check'">
            <label class="label">Scan-Methode</label>
            <div class="flex rounded-lg border border-gray-200 dark:border-slate-600 overflow-hidden text-sm">
              <button type="button" class="flex-1 py-1.5 transition-colors"
                :class="form.scan_method !== 'trivy' ? 'bg-ks-600 text-white font-medium' : 'text-gray-500 dark:text-slate-400 hover:bg-gray-50 dark:hover:bg-slate-700'"
                @click="form.scan_method = 'osv'">OSV.dev</button>
              <button type="button" class="flex-1 py-1.5 transition-colors border-l border-gray-200 dark:border-slate-600"
                :class="form.scan_method === 'trivy' ? 'bg-ks-600 text-white font-medium' : 'text-gray-500 dark:text-slate-400 hover:bg-gray-50 dark:hover:bg-slate-700'"
                @click="form.scan_method = 'trivy'">Trivy</button>
            </div>
          </div>
          <div>
            <label class="label">Name</label>
            <input v-model="form.name" class="input" :placeholder="form.job_type === 'cve_check' ? 'Wöchentlicher CVE-Check' : 'Wöchentlicher Patch'" />
          </div>
          <div>
            <label class="label">Cron-Ausdruck</label>
            <input v-model="form.cron_expr" class="input font-mono" placeholder="0 2 * * 0" />
            <p class="text-xs text-gray-400 dark:text-slate-500 mt-1">Format: Minute Stunde Tag Monat Wochentag</p>
          </div>
          <div class="flex flex-wrap gap-2 mt-1">
            <button
              v-for="ex in examples" :key="ex.expr"
              class="text-xs bg-gray-100 hover:bg-gray-200 text-gray-700 dark:bg-slate-700 dark:hover:bg-slate-600 dark:text-slate-200 px-2 py-1 rounded transition-colors"
              @click="form.cron_expr = ex.expr"
            >{{ ex.label }}</button>
          </div>
          <div>
            <label class="label">Ziel</label>
            <select v-model="form.target_type" class="input">
              <option value="all">Alle Hosts</option>
              <option value="group">Gruppe</option>
              <option value="host">Einzelner Host</option>
            </select>
          </div>
          <div v-if="form.target_type !== 'all'">
            <label class="label">{{ form.target_type === 'group' ? 'Gruppe' : 'Host' }}</label>
            <select v-if="form.target_type === 'group'" v-model="form.target_value" class="input">
              <option value="">— Gruppe wählen —</option>
              <option v-for="g in groups" :key="g" :value="g">{{ g }}</option>
            </select>
            <select v-else-if="form.target_type === 'host' && hosts.length" v-model="form.target_value" class="input">
              <option value="">— Host wählen —</option>
              <option v-for="h in hosts" :key="h.id" :value="String(h.id)">{{ h.hostname }} ({{ h.ip_address }})</option>
            </select>
            <input v-else v-model="form.target_value" class="input" placeholder="Host-ID" />
          </div>
          <div class="flex items-center gap-2">
            <input type="checkbox" v-model="form.enabled" :true-value="1" :false-value="0" id="sj-enabled" />
            <label for="sj-enabled" class="text-sm text-gray-700 dark:text-gray-300">Sofort aktivieren</label>
          </div>
          <div v-if="form.job_type !== 'cve_check'">
            <label class="label">Playbook</label>
            <select v-model="form.playbook_id" class="input">
              <option :value="null">Standard-Patching (OS-basiert)</option>
              <option v-for="pb in playbooks" :key="pb.id" :value="pb.id">{{ pb.name }}</option>
            </select>
          </div>
        </div>
        <div class="flex gap-3 mt-5 justify-end">
          <button class="btn-ghost" @click="modal.open = false">Abbrechen</button>
          <button class="btn-primary" @click="save">Speichern</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { schedulerApi, hostsApi, playbooksApi } from '../api/index.js'

const router    = useRouter()
const jobs      = ref([])
const groups    = ref([])
const hosts     = ref([])
const playbooks = ref([])
const modal  = reactive({ open: false, id: null })
const form   = reactive({ name: '', job_type: 'patch', scan_method: 'osv', cron_expr: '0 2 * * 0', target_type: 'all', target_value: '', enabled: 1, playbook_id: null })

const examples = [
  { label: 'So 02:00',        expr: '0 2 * * 0' },
  { label: 'Tägl. 03:00',     expr: '0 3 * * *' },
  { label: 'Mo-Fr 04:00',     expr: '0 4 * * 1-5' },
  { label: '1. des Monats',   expr: '0 2 1 * *' },
  { label: 'Sa+So 01:00',     expr: '0 1 * * 6,0' },
]

function fmtDate(iso) {
  return iso ? new Date(iso).toLocaleString('de-DE') : '—'
}

function openCreate() {
  Object.assign(form, { name: '', job_type: 'patch', scan_method: 'osv', cron_expr: '0 2 * * 0', target_type: 'all', target_value: '', enabled: 1, playbook_id: null })
  modal.id = null; modal.open = true
}

function openEdit(sj) {
  Object.assign(form, { ...sj })
  modal.id = sj.id; modal.open = true
}

async function toggle(sj) {
  await schedulerApi.update(sj.id, { enabled: sj.enabled ? 0 : 1 })
  await load()
}

async function save() {
  const payload = { ...form }
  if (payload.target_type === 'all') delete payload.target_value
  if (modal.id) await schedulerApi.update(modal.id, payload)
  else           await schedulerApi.create(payload)
  modal.open = false
  await load()
}

async function remove(sj) {
  if (confirm(`Zeitplan "${sj.name}" löschen?`)) {
    await schedulerApi.remove(sj.id)
    await load()
  }
}

async function runNow(sj) {
  await schedulerApi.runNow(sj.id)
  router.push('/jobs')
}

async function load() {
  const { data } = await schedulerApi.list()
  jobs.value = data
}

onMounted(async () => {
  await load()
  const [groupsRes, hostsRes, playbooksRes] = await Promise.all([hostsApi.listGroups(), hostsApi.list(), playbooksApi.list()])
  groups.value    = groupsRes.data
  hosts.value     = hostsRes.data
  playbooks.value = playbooksRes.data
})
</script>
