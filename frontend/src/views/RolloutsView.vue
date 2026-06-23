<template>
  <div>
    <div class="flex items-center justify-between mb-5">
      <div>
        <h1 class="text-xl font-bold text-gray-900 dark:text-white">Staged Rollouts</h1>
        <p class="text-sm text-gray-500 dark:text-slate-400 mt-0.5">Schrittweise Patch-Rollouts mit Freigabe-Gates.</p>
      </div>
      <button class="btn-primary text-sm" @click="openCreate">+ Neuer Rollout</button>
    </div>

    <!-- Rollout-Liste -->
    <div v-if="loading" class="text-gray-400 text-sm">Laden…</div>
    <div v-else-if="!rollouts.length" class="bg-white dark:bg-slate-800 rounded-xl ring-1 ring-gray-200 dark:ring-slate-700 p-8 text-center text-gray-400 text-sm">
      Noch keine Rollouts vorhanden.
    </div>

    <div v-for="r in rollouts" :key="r.id" class="mb-4 bg-white dark:bg-slate-800 rounded-xl ring-1 ring-gray-200 dark:ring-slate-700 overflow-hidden">
      <!-- Header -->
      <div class="flex items-center gap-3 px-4 py-3 border-b border-gray-100 dark:border-slate-700">
        <span class="font-semibold text-gray-800 dark:text-slate-100 flex-1">{{ r.name }}</span>
        <span class="text-xs px-2 py-0.5 rounded-full font-medium" :class="statusClass(r.status)">{{ r.status }}</span>
        <span class="text-xs text-gray-400 dark:text-slate-500">{{ fmtDate(r.created_at) }}</span>
        <button v-if="r.status === 'draft'" class="btn-primary text-xs py-1 px-3" @click="start(r)">▶ Starten</button>
        <button v-if="r.status === 'paused'" class="btn-primary text-xs py-1 px-3" @click="approve(r)">✓ Freigeben</button>
        <button v-if="['running','paused'].includes(r.status)" class="btn-ghost text-xs py-1 px-3" @click="cancel(r)">Abbrechen</button>
        <button v-if="['done','failed','cancelled','draft'].includes(r.status)" class="p-1 text-gray-400 hover:text-red-600" @click="remove(r)" title="Löschen">
          <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16"/></svg>
        </button>
      </div>

      <!-- Stages -->
      <div class="flex items-start gap-0 px-4 py-3 overflow-x-auto">
        <template v-for="(stage, idx) in r.stages" :key="stage.id">
          <div class="flex flex-col items-center min-w-[120px] text-center">
            <div class="w-8 h-8 rounded-full flex items-center justify-center text-xs font-bold mb-1"
              :class="stageClass(stage.status, r.current_stage === stage.stage_order && r.status === 'running')">
              {{ idx + 1 }}
            </div>
            <div class="text-xs font-medium text-gray-700 dark:text-slate-200 max-w-[100px] truncate">{{ stage.name }}</div>
            <div class="text-[10px] text-gray-400 dark:text-slate-500 mt-0.5">{{ stage.target_type }}{{ stage.target_value ? '/' + stage.target_value : '' }}</div>
            <div v-if="stage.require_approval" class="text-[10px] text-amber-500 mt-0.5">🔑 Freigabe</div>
            <div v-if="stage.delay_minutes" class="text-[10px] text-gray-400 mt-0.5">⏱ {{ stage.delay_minutes }}min</div>
          </div>
          <div v-if="idx < r.stages.length - 1" class="flex-1 h-0.5 mt-4 mx-1 min-w-[24px]"
            :class="stage.status === 'done' ? 'bg-green-400' : 'bg-gray-200 dark:bg-slate-700'"></div>
        </template>
      </div>

      <!-- Live-Log -->
      <div v-if="liveLogs[r.id]?.length" class="border-t border-gray-100 dark:border-slate-700 px-4 py-2">
        <div class="font-mono text-xs text-gray-600 dark:text-slate-300 max-h-24 overflow-y-auto space-y-0.5">
          <div v-for="(line, i) in liveLogs[r.id]" :key="i">{{ line }}</div>
        </div>
      </div>
    </div>

    <!-- Create Modal -->
    <div v-if="modal.open" class="fixed inset-0 bg-gray-900/60 flex items-center justify-center z-50 px-4">
      <div class="bg-white dark:bg-slate-800 rounded-2xl shadow-2xl ring-1 ring-gray-200 dark:ring-slate-700 p-6 w-full max-w-lg max-h-[90vh] overflow-y-auto">
        <h2 class="text-lg font-bold text-gray-800 dark:text-slate-100 mb-4">Neuer Rollout</h2>
        <div class="space-y-3">
          <div>
            <label class="label">Name</label>
            <input v-model="form.name" class="input" placeholder="z.B. Q2-Sicherheits-Rollout" />
          </div>
          <div class="border-t border-gray-100 dark:border-slate-700 pt-3">
            <div class="flex items-center justify-between mb-2">
              <label class="label mb-0">Stages</label>
              <button class="btn-ghost text-xs py-1 px-2" @click="addStage">+ Stage</button>
            </div>
            <div v-for="(s, i) in form.stages" :key="i" class="bg-gray-50 dark:bg-slate-900/40 rounded-lg p-3 mb-2 space-y-2">
              <div class="flex items-center gap-2">
                <span class="text-xs font-bold text-gray-400 w-4">{{ i + 1 }}</span>
                <input v-model="s.name" class="input text-sm flex-1" placeholder="Stage-Name (z.B. Dev)" />
                <button class="text-gray-300 hover:text-red-500" @click="form.stages.splice(i,1)">✕</button>
              </div>
              <div class="flex gap-2">
                <select v-model="s.target_type" class="input text-xs w-28">
                  <option value="all">Alle Hosts</option>
                  <option value="group">Gruppe</option>
                  <option value="host">Host (ID)</option>
                </select>
                <input v-if="s.target_type !== 'all'" v-model="s.target_value" class="input text-xs flex-1" placeholder="Wert…" />
              </div>
              <div class="flex items-center gap-4 text-xs text-gray-500 dark:text-slate-400">
                <label class="flex items-center gap-1">
                  <input type="checkbox" v-model="s.require_approval" class="accent-ks-600" />
                  Freigabe erforderlich
                </label>
                <label class="flex items-center gap-1">
                  Pause
                  <input type="number" v-model.number="s.delay_minutes" min="0" class="input w-16 text-xs py-0.5 px-1" /> min
                </label>
              </div>
            </div>
          </div>
        </div>
        <div class="flex gap-3 mt-5 justify-end">
          <button class="btn-ghost" @click="modal.open = false">Abbrechen</button>
          <button class="btn-primary" :disabled="!form.name || !form.stages.length" @click="save">Erstellen</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, onUnmounted } from 'vue'
import { rolloutsApi } from '../api/index.js'
import { useWsStore } from '../stores/ws.js'

const ws       = useWsStore()
const rollouts = ref([])
const loading  = ref(true)
const liveLogs = reactive({})
const modal    = reactive({ open: false })
const form     = reactive({ name: '', stages: [] })

function statusClass(s) {
  return {
    draft:     'bg-gray-100 text-gray-600 dark:bg-slate-700 dark:text-slate-300',
    running:   'bg-blue-100 text-blue-700 dark:bg-blue-900/50 dark:text-blue-300 animate-pulse',
    paused:    'bg-amber-100 text-amber-700 dark:bg-amber-900/50 dark:text-amber-300',
    done:      'bg-green-100 text-green-700 dark:bg-green-900/50 dark:text-green-300',
    failed:    'bg-red-100 text-red-700 dark:bg-red-900/50 dark:text-red-300',
    cancelled: 'bg-gray-100 text-gray-500',
  }[s] ?? 'bg-gray-100 text-gray-500'
}

function stageClass(status, isActive) {
  if (isActive) return 'bg-blue-500 text-white animate-pulse'
  return {
    done:    'bg-green-500 text-white',
    running: 'bg-blue-500 text-white animate-pulse',
    failed:  'bg-red-500 text-white',
    skipped: 'bg-gray-300 text-gray-600',
    pending: 'bg-gray-200 text-gray-500 dark:bg-slate-700 dark:text-slate-400',
  }[status] ?? 'bg-gray-200 text-gray-500 dark:bg-slate-700 dark:text-slate-400'
}

function fmtDate(iso) {
  return iso ? new Date(iso).toLocaleString('de-DE', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' }) : '—'
}

async function fetchAll() {
  try { rollouts.value = (await rolloutsApi.list()).data } finally { loading.value = false }
}

function openCreate() {
  form.name = ''; form.stages = [{ name: '', target_type: 'all', target_value: '', delay_minutes: 0, require_approval: true }]
  modal.open = true
}

function addStage() {
  form.stages.push({ name: '', target_type: 'all', target_value: '', delay_minutes: 0, require_approval: true })
}

async function save() {
  await rolloutsApi.create({ name: form.name, stages: form.stages })
  modal.open = false; await fetchAll()
}

async function start(r)   { await rolloutsApi.start(r.id);   await fetchAll() }
async function approve(r) { await rolloutsApi.approve(r.id); await fetchAll() }
async function cancel(r)  { if (confirm(`Rollout "${r.name}" abbrechen?`)) { await rolloutsApi.cancel(r.id); await fetchAll() } }
async function remove(r)  { if (confirm(`Rollout "${r.name}" löschen?`)) { await rolloutsApi.remove(r.id); await fetchAll() } }

let unsubUpdate
onMounted(async () => {
  await fetchAll()
  unsubUpdate = ws.on('rollout_update', (msg) => {
    if (!liveLogs[msg.rollout_id]) liveLogs[msg.rollout_id] = []
    if (msg.msg) liveLogs[msg.rollout_id].push(msg.msg)
    const r = rollouts.value.find(r => r.id === msg.rollout_id)
    if (r) { r.status = msg.status; if (msg.current_stage !== null) r.current_stage = msg.current_stage }
    else fetchAll()
  })
})
onUnmounted(() => unsubUpdate?.())
</script>
