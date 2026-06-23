<template>
  <div>
    <!-- Header -->
    <div class="flex items-center justify-between mb-4">
      <h1 class="text-xl font-bold text-gray-900 dark:text-white">
        Hosts
        <span class="ml-2 text-sm font-normal text-gray-400 dark:text-slate-500">
          {{ filtered.length }}<template v-if="filtered.length !== hosts.hosts.length"> / {{ hosts.hosts.length }}</template>
        </span>
      </h1>
      <div v-if="auth.isAdmin" class="flex gap-2">
        <button class="btn-ghost" @click="syncModal.open = true">Inventory-Sync</button>
        <button class="btn-primary" @click="openCreate">+ Host hinzufügen</button>
      </div>
    </div>

    <!-- Filter bar -->
    <div class="flex flex-wrap items-center gap-2 mb-3">
      <!-- Search -->
      <div class="relative">
        <svg class="absolute left-2.5 top-2 w-4 h-4 text-gray-400 pointer-events-none" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z"/>
        </svg>
        <input
          v-model="search"
          class="input pl-8 py-1.5 text-sm w-52"
          placeholder="Hostname, IP, Gruppe…"
        />
      </div>

      <!-- Group pills -->
      <div class="flex gap-1 flex-wrap">
        <button
          class="filter-pill"
          :class="filterGroup === null ? 'filter-pill-active' : 'filter-pill-off'"
          @click="filterGroup = null"
        >Alle</button>
        <button
          v-for="g in groups"
          :key="g"
          class="filter-pill"
          :class="filterGroup === g ? 'filter-pill-active' : 'filter-pill-off'"
          @click="filterGroup = filterGroup === g ? null : g"
        >{{ g }}</button>
      </div>

      <!-- OS pills -->
      <div class="flex gap-1 ml-auto">
        <button
          v-for="os in ['debian','ubuntu','suse']"
          :key="os"
          class="filter-pill"
          :class="filterOs === os ? osBadge(os) + ' !text-xs' : 'filter-pill-off'"
          @click="filterOs = filterOs === os ? null : os"
        >{{ os }}</button>
      </div>
    </div>

    <!-- Table -->
    <div class="bg-white dark:bg-slate-800 rounded-xl ring-1 ring-gray-200 dark:ring-slate-700 overflow-hidden">
      <div class="overflow-x-auto">
        <table class="w-full text-sm">
          <thead>
            <tr class="bg-gray-50 dark:bg-slate-700/60 border-b border-gray-200 dark:border-slate-700 text-left">
              <th class="th cursor-pointer select-none" @click="sort('hostname')">
                Hostname{{ sortIndicator('hostname') }}
              </th>
              <th class="th">IP</th>
              <th class="th cursor-pointer select-none" @click="sort('os_type')">
                OS{{ sortIndicator('os_type') }}
              </th>
              <th class="th">Version</th>
              <th class="th cursor-pointer select-none" @click="sort('group_name')">
                Gruppe{{ sortIndicator('group_name') }}
              </th>
              <th class="th">SSH</th>
              <th class="th cursor-pointer select-none" @click="sort('status')">
                Status{{ sortIndicator('status') }}
              </th>
              <th class="th text-center">Score</th>
              <th class="th w-36"></th>
            </tr>
          </thead>
          <tbody class="divide-y divide-gray-100 dark:divide-slate-700/60">
            <tr v-if="hosts.loading">
              <td colspan="8" class="py-10 text-center text-gray-400 dark:text-slate-500">Laden…</td>
            </tr>
            <tr v-else-if="filtered.length === 0">
              <td colspan="8" class="py-10 text-center text-gray-400 dark:text-slate-500">Keine Hosts gefunden</td>
            </tr>
            <tr
              v-for="h in filtered"
              :key="h.id"
              class="hover:bg-slate-50 dark:hover:bg-slate-700/30 transition-colors group"
              :class="!h.enabled && 'opacity-40'"
            >
              <td class="td">
                <span class="font-semibold text-gray-900 dark:text-white">{{ h.hostname }}</span>
                <p v-if="h.comment" class="text-xs text-gray-400 dark:text-slate-500 truncate max-w-xs" :title="h.comment">{{ h.comment }}</p>
              </td>
              <td class="td font-mono text-xs text-gray-500 dark:text-slate-400">{{ h.ip }}</td>
              <td class="td">
                <span class="badge text-xs" :class="osBadge(h.os_type)">{{ h.os_type }}</span>
              </td>
              <td class="td text-gray-500 dark:text-slate-400 text-xs">{{ h.os_version || '—' }}</td>
              <td class="td text-gray-500 dark:text-slate-400 text-xs">{{ h.group_name || '—' }}</td>
              <td class="td font-mono text-xs text-gray-400 dark:text-slate-500">{{ h.ssh_user }}:{{ h.ssh_port }}</td>
              <td class="td">
                <span class="badge text-xs" :class="statusBadge(h.status)">{{ h.status ?? 'unknown' }}</span>
              </td>
              <td class="td text-center">
                <span v-if="scoreMap[h.id]"
                  class="inline-flex items-center justify-center w-7 h-7 rounded-full text-xs font-bold"
                  :class="scoreBadge(scoreMap[h.id])"
                  :title="`Score: ${scoreMap[h.id]}`"
                >{{ scoreMap[h.id] }}</span>
                <span v-else class="text-gray-300 dark:text-slate-600 text-xs">—</span>
              </td>
              <!-- Hover-Actions -->
              <td class="td pr-3">
                <div class="flex items-center justify-end gap-0.5 opacity-0 group-hover:opacity-100 transition-opacity">
                  <button @click="factsHost = h"    class="act-btn" title="System-Facts">
                    <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.75" d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z"/></svg>
                  </button>
                  <button @click="cveHost = h"      class="act-btn" title="CVE-Check">
                    <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.75" d="M9 12l2 2 4-4m5.618-4.016A11.955 11.955 0 0112 2.944a11.955 11.955 0 01-8.618 3.04A12.02 12.02 0 003 9c0 5.591 3.824 10.29 9 11.622 5.176-1.332 9-6.03 9-11.622 0-1.042-.133-2.052-.382-3.016z"/></svg>
                  </button>
                  <button @click="terminalHost = h" class="act-btn" title="SSH-Terminal">
                    <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.75" d="M8 9l3 3-3 3m5 0h3M5 20h14a2 2 0 002-2V6a2 2 0 00-2-2H5a2 2 0 00-2 2v12a2 2 0 002 2z"/></svg>
                  </button>
                  <template v-if="auth.isAdmin">
                    <button @click="openEdit(h)"    class="act-btn" title="Bearbeiten">
                      <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.75" d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z"/></svg>
                    </button>
                    <button @click="confirmRemove(h)" class="act-btn act-btn-danger" title="Löschen">
                      <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.75" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16"/></svg>
                    </button>
                  </template>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- ── Modals (unverändert) ─────────────────────────────────────── -->

    <!-- Inventory-Sync -->
    <div v-if="syncModal.open" class="fixed inset-0 bg-gray-900/60 flex items-center justify-center z-50 px-4">
      <div class="bg-white dark:bg-slate-800 rounded-2xl shadow-2xl ring-1 ring-gray-200 dark:ring-slate-700 p-6 w-full max-w-lg">
        <h2 class="text-lg font-bold text-ks-600 dark:text-ks-300 mb-1">Inventory-Sync</h2>
        <p class="text-sm text-gray-500 dark:text-slate-400 mb-4">
          Hosts aus <code class="text-ks-600 bg-ks-50 dark:bg-ks-900/40 px-1 rounded">ansible/inventory/hosts.yml</code> importieren.
        </p>
        <div v-if="!syncModal.preview && !syncModal.loading">
          <button class="btn-ghost w-full mb-3" @click="loadPreview">Vorschau laden</button>
        </div>
        <div v-if="syncModal.loading" class="text-gray-400 text-sm mb-3">Lade Vorschau…</div>
        <div v-if="syncModal.preview" class="mb-4">
          <div class="text-sm text-gray-600 dark:text-slate-400 mb-2">
            {{ syncModal.preview.count }} Hosts in
            <code class="text-xs text-gray-400">{{ syncModal.preview.path }}</code>
          </div>
          <div class="bg-gray-50 dark:bg-slate-700 border border-gray-200 dark:border-slate-600 rounded-lg p-2 max-h-40 overflow-y-auto text-xs space-y-0.5">
            <div v-for="h in syncModal.preview.hosts" :key="h.hostname" class="flex gap-2 text-gray-700 dark:text-slate-300">
              <span class="w-40 truncate font-medium">{{ h.hostname }}</span>
              <span class="text-gray-400">{{ h.ip }}</span>
              <span class="badge ml-auto" :class="osBadge(h.os_type)">{{ h.os_type }}</span>
            </div>
          </div>
        </div>
        <div v-if="syncModal.preview" class="flex gap-4 mb-4">
          <label class="flex items-center gap-2 cursor-pointer">
            <input type="radio" v-model="syncModal.mode" value="merge" />
            <span class="text-sm text-gray-700 dark:text-slate-300">Merge <span class="text-gray-400">(neue anlegen, bestehende aktualisieren)</span></span>
          </label>
          <label class="flex items-center gap-2 cursor-pointer">
            <input type="radio" v-model="syncModal.mode" value="replace" />
            <span class="text-sm text-red-600">Replace <span class="text-gray-400">(alle ersetzen)</span></span>
          </label>
        </div>
        <div v-if="syncModal.result" class="text-sm mb-3" :class="syncModal.result.ok ? 'text-green-600' : 'text-red-600'">
          ✓ {{ syncModal.result.created }} angelegt, {{ syncModal.result.updated }} aktualisiert
        </div>
        <div class="flex gap-3 justify-end">
          <button class="btn-ghost" @click="syncModal.open = false; syncModal.preview = null; syncModal.result = null">Schließen</button>
          <button v-if="syncModal.preview && !syncModal.result" class="btn-primary" :disabled="syncModal.syncing" @click="runSync">
            {{ syncModal.syncing ? 'Importiere…' : 'Jetzt importieren' }}
          </button>
        </div>
      </div>
    </div>

    <!-- Add / Edit Host -->
    <div v-if="modal.open" class="fixed inset-0 bg-gray-900/60 flex items-center justify-center z-50 px-4">
      <div class="bg-white dark:bg-slate-800 rounded-2xl shadow-2xl ring-1 ring-gray-200 dark:ring-slate-700 p-6 w-full max-w-md max-h-[92vh] flex flex-col">
        <h2 class="text-lg font-bold text-ks-600 dark:text-ks-300 mb-4">{{ modal.id ? 'Host bearbeiten' : 'Host hinzufügen' }}</h2>
        <div class="space-y-3 overflow-y-auto flex-1 pr-1">
          <div><label class="label">Hostname</label><input v-model="form.hostname" class="input" placeholder="srv-debian-01" /></div>
          <div><label class="label">IP-Adresse</label><input v-model="form.ip" class="input" placeholder="10.0.0.1" /></div>
          <div>
            <label class="label">OS-Typ</label>
            <select v-model="form.os_type" class="input">
              <option value="debian">Debian</option>
              <option value="ubuntu">Ubuntu</option>
              <option value="suse">SUSE / SLES</option>
            </select>
          </div>
          <div><label class="label">OS-Version (optional)</label><input v-model="form.os_version" class="input" placeholder="12 / 22.04 / 15.5" /></div>
          <div class="grid grid-cols-2 gap-3">
            <div><label class="label">SSH-User</label><input v-model="form.ssh_user" class="input" /></div>
            <div><label class="label">SSH-Port</label><input v-model.number="form.ssh_port" class="input" type="number" /></div>
          </div>
          <div><label class="label">Gruppe (optional)</label><input v-model="form.group_name" class="input" placeholder="production" /></div>
          <div><label class="label">Kommentar (optional)</label><input v-model="form.comment" class="input" placeholder="z. B. Standort, Verwendungszweck…" /></div>
          <!-- Host-Variablen -->
          <div>
            <button type="button" class="flex items-center gap-1 text-xs text-gray-400 dark:text-slate-500 hover:text-gray-600 dark:hover:text-slate-300 mb-1" @click="form._varsOpen = !form._varsOpen">
              <span>{{ form._varsOpen ? '▾' : '▸' }}</span> Ansible Host-Variablen (optional)
            </button>
            <template v-if="form._varsOpen">
              <textarea
                v-model="form._varsRaw"
                class="input font-mono text-xs resize-y h-28"
                :class="form._varsError ? 'ring-2 ring-red-400' : ''"
                placeholder='{"proxy_env": {"http_proxy": "http://proxy:8080"}, "ansible_become_user": "root"}'
                spellcheck="false"
                @blur="validateVars"
              />
              <p v-if="form._varsError" class="text-xs text-red-500 mt-0.5">{{ form._varsError }}</p>
              <p v-else class="text-xs text-gray-400 dark:text-slate-500 mt-0.5">
                Beliebige Ansible-Variablen als JSON — überschreiben globale Einstellungen für diesen Host.
              </p>
            </template>
          </div>
        </div>
        <div class="flex gap-3 mt-5 justify-end">
          <button class="btn-ghost" @click="modal.open = false">Abbrechen</button>
          <button class="btn-primary" @click="save">Speichern</button>
        </div>
      </div>
    </div>

    <TerminalModal :show="!!terminalHost" :host="terminalHost" @close="terminalHost = null" />
    <FactsModal    :show="!!factsHost"    :host="factsHost"    @close="factsHost = null" />
    <CVEModal      :show="!!cveHost"      :host="cveHost"      @close="cveHost = null" />
  </div>
</template>

<script setup>
import { reactive, ref, computed, onMounted } from 'vue'
import { inventorySyncApi, complianceApi } from '../api/index.js'
import TerminalModal from '../components/TerminalModal.vue'
import FactsModal    from '../components/FactsModal.vue'
import CVEModal      from '../components/CVEModal.vue'
import { useHostsStore } from '../stores/hosts.js'
import { useAuthStore }  from '../stores/auth.js'

const auth  = useAuthStore()
const hosts = useHostsStore()

const terminalHost = ref(null)
const scoreMap     = ref({})
const factsHost    = ref(null)
const cveHost      = ref(null)
const modal        = reactive({ open: false, id: null })
const form         = reactive({ hostname: '', ip: '', os_type: 'debian', os_version: '', ssh_user: 'ansible', ssh_port: 22, group_name: '', comment: '', host_vars: null, _varsRaw: '', _varsOpen: false, _varsError: '' })
const syncModal    = reactive({ open: false, preview: null, loading: false, syncing: false, mode: 'merge', result: null })

// Filter & sort state
const search      = ref('')
const filterGroup = ref(null)
const filterOs    = ref(null)
const sortBy      = ref('hostname')
const sortDir     = ref(1) // 1 = asc, -1 = desc

const groups = computed(() => {
  const gs = [...new Set(hosts.hosts.map(h => h.group_name).filter(Boolean))].sort()
  return gs
})

const filtered = computed(() => {
  let list = hosts.hosts
  const q = search.value.toLowerCase()
  if (q) list = list.filter(h =>
    h.hostname.toLowerCase().includes(q) ||
    h.ip.includes(q) ||
    (h.group_name ?? '').toLowerCase().includes(q) ||
    (h.comment ?? '').toLowerCase().includes(q)
  )
  if (filterGroup.value) list = list.filter(h => h.group_name === filterGroup.value)
  if (filterOs.value)    list = list.filter(h => h.os_type === filterOs.value)

  const key = sortBy.value
  return [...list].sort((a, b) => {
    const av = (a[key] ?? '').toString().toLowerCase()
    const bv = (b[key] ?? '').toString().toLowerCase()
    return av < bv ? -sortDir.value : av > bv ? sortDir.value : 0
  })
})

function sort(field) {
  if (sortBy.value === field) sortDir.value = -sortDir.value
  else { sortBy.value = field; sortDir.value = 1 }
}

function sortIndicator(field) {
  if (sortBy.value !== field) return ''
  return sortDir.value === 1 ? ' ↑' : ' ↓'
}

function osBadge(os) {
  return { debian: 'bg-blue-100 text-blue-700', ubuntu: 'bg-orange-100 text-orange-700', suse: 'bg-green-100 text-green-700' }[os] ?? 'bg-gray-100 text-gray-600'
}

function scoreBadge(s) {
  return { A: 'bg-green-100 text-green-700', B: 'bg-lime-100 text-lime-700',
           C: 'bg-yellow-100 text-yellow-700', D: 'bg-orange-100 text-orange-700',
           F: 'bg-red-100 text-red-700' }[s] ?? 'bg-gray-100 text-gray-500'
}

function statusBadge(s) {
  return {
    ok:              'bg-green-100 text-green-700',
    updating:        'bg-blue-100 text-blue-700',
    error:           'bg-red-100 text-red-700',
    reboot_required: 'bg-yellow-100 text-yellow-700',
  }[s] ?? 'bg-gray-100 text-gray-500'
}

async function loadPreview() {
  syncModal.loading = true
  try { syncModal.preview = (await inventorySyncApi.preview()).data }
  catch (e) { alert(e.response?.data?.detail ?? 'Fehler') }
  finally   { syncModal.loading = false }
}

async function runSync() {
  syncModal.syncing = true
  try { syncModal.result = (await inventorySyncApi.sync(syncModal.mode)).data; await hosts.fetchAll() }
  catch (e) { alert(e.response?.data?.detail ?? 'Fehler') }
  finally   { syncModal.syncing = false }
}

function openCreate() {
  Object.assign(form, { hostname: '', ip: '', os_type: 'debian', os_version: '', ssh_user: 'ansible', ssh_port: 22, group_name: '', comment: '', host_vars: null, _varsRaw: '', _varsOpen: false, _varsError: '' })
  modal.id = null; modal.open = true
}

function openEdit(h) {
  const varsRaw = h.host_vars ? JSON.stringify(h.host_vars, null, 2) : ''
  Object.assign(form, { ...h, _varsRaw: varsRaw, _varsOpen: !!varsRaw, _varsError: '' })
  modal.id = h.id; modal.open = true
}

function validateVars() {
  const raw = form._varsRaw.trim()
  if (!raw) { form._varsError = ''; return true }
  try { JSON.parse(raw); form._varsError = ''; return true }
  catch (e) { form._varsError = 'Ungültiges JSON: ' + e.message; return false }
}

async function save() {
  if (!validateVars()) return
  const raw = form._varsRaw.trim()
  const payload = { ...form }
  payload.host_vars = raw ? JSON.parse(raw) : null
  delete payload._varsRaw; delete payload._varsOpen; delete payload._varsError
  if (!payload.os_version) delete payload.os_version
  if (!payload.group_name) delete payload.group_name
  if (!payload.comment)    delete payload.comment
  if (modal.id) await hosts.update(modal.id, payload)
  else           await hosts.create(payload)
  modal.open = false
}

async function confirmRemove(h) {
  if (confirm(`Host "${h.hostname}" löschen?`)) await hosts.remove(h.id)
}

onMounted(async () => {
  hosts.fetchAll()
  try {
    const { data } = await complianceApi.summary()
    scoreMap.value = Object.fromEntries(data.map(h => [h.host_id, h.score]))
  } catch { /* Compliance optional */ }
})
</script>

<style scoped>
.th {
  @apply px-3 py-2.5 text-xs font-semibold text-gray-500 dark:text-slate-400 uppercase tracking-wide whitespace-nowrap;
}
.td {
  @apply px-3 py-2;
}
.act-btn {
  @apply p-1 rounded text-gray-400 hover:text-ks-600 hover:bg-ks-50 dark:hover:text-ks-300 dark:hover:bg-ks-900/30 transition-colors;
}
.act-btn-danger {
  @apply hover:text-red-600 hover:bg-red-50 dark:hover:text-red-400 dark:hover:bg-red-900/20;
}
.filter-pill {
  @apply px-2.5 py-0.5 rounded-full text-xs font-medium transition-colors cursor-pointer;
}
.filter-pill-active {
  @apply bg-ks-600 text-white;
}
.filter-pill-off {
  @apply bg-gray-100 text-gray-600 hover:bg-gray-200 dark:bg-slate-700 dark:text-slate-300 dark:hover:bg-slate-600;
}
</style>
