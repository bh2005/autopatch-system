<template>
  <div>
    <div class="flex items-center justify-between mb-6">
      <div>
        <h1 class="text-xl font-bold">Wartungsfenster</h1>
        <p class="text-sm text-gray-500 dark:text-slate-400 mt-1">
          Definiert, wann der Scheduler Patch-Jobs ausführen darf. Ohne Fenster läuft der Scheduler ohne Einschränkung.
        </p>
      </div>
      <button class="btn-primary" @click="openCreate">+ Neues Fenster</button>
    </div>

    <div v-if="loading" class="text-gray-400 dark:text-slate-500">Laden…</div>

    <div v-else-if="!windows.length" class="card text-center py-10">
      <p class="text-gray-400 dark:text-slate-500 text-sm">Keine Wartungsfenster konfiguriert.</p>
      <p class="text-gray-400 dark:text-slate-500 text-xs mt-1">Ohne Fenster greift der Scheduler ohne zeitliche Einschränkung.</p>
    </div>

    <div v-else class="space-y-2">
      <div v-for="w in windows" :key="w.id" class="card flex items-center gap-4">
        <div class="flex-1 min-w-0">
          <div class="flex items-center gap-2 mb-1.5">
            <span class="font-semibold text-gray-800 dark:text-gray-100">{{ w.name }}</span>
            <span class="badge" :class="w.enabled ? 'bg-green-100 text-green-700 dark:bg-green-900/40 dark:text-green-300' : 'bg-gray-100 text-gray-500 dark:bg-slate-700 dark:text-slate-400'">
              {{ w.enabled ? 'Aktiv' : 'Inaktiv' }}
            </span>
          </div>
          <div class="text-xs text-gray-500 dark:text-slate-400 flex flex-wrap items-center gap-4">
            <span>Ziel: <strong class="text-gray-700 dark:text-gray-300">{{ targetLabel(w) }}</strong></span>
            <span>Zeit: <strong class="text-gray-700 dark:text-gray-300 font-mono">{{ w.start_time }}–{{ w.end_time }} UTC</strong></span>
            <span class="flex gap-0.5">
              <span
                v-for="(d, i) in DAY_LABELS"
                :key="i"
                class="w-6 h-6 rounded text-center leading-6 text-[10px] font-bold transition-colors"
                :class="isDay(w, i) ? 'bg-ks-600 text-white' : 'bg-gray-100 dark:bg-slate-700 text-gray-400 dark:text-slate-500'"
              >{{ d }}</span>
            </span>
          </div>
        </div>
        <div class="flex gap-2 flex-shrink-0">
          <button class="btn-ghost text-xs py-1 px-2" @click="openEdit(w)">Bearbeiten</button>
          <button class="btn-danger text-xs py-1 px-2" @click="remove(w)">Löschen</button>
        </div>
      </div>
    </div>

    <!-- Create / Edit Modal -->
    <div v-if="modal.open" class="fixed inset-0 bg-gray-900/60 flex items-center justify-center z-50 px-4">
      <div class="bg-white dark:bg-slate-800 rounded-2xl shadow-2xl ring-1 ring-gray-200 dark:ring-slate-700 w-full max-w-lg p-6">
        <h2 class="text-lg font-bold text-ks-600 dark:text-ks-300 mb-5">{{ modal.id ? 'Fenster bearbeiten' : 'Neues Wartungsfenster' }}</h2>
        <div class="space-y-4">
          <div>
            <label class="label">Name</label>
            <input v-model="form.name" class="input" placeholder="z.B. Nacht-Patching Produktion" />
          </div>

          <div class="grid grid-cols-2 gap-3">
            <div>
              <label class="label">Zieltyp</label>
              <select v-model="form.target_type" class="input">
                <option value="all">Alle Hosts</option>
                <option value="group">Gruppe</option>
                <option value="host">Einzelner Host</option>
              </select>
            </div>
            <div v-if="form.target_type !== 'all'">
              <label class="label">{{ form.target_type === 'group' ? 'Gruppenname' : 'Host-ID' }}</label>
              <input v-model="form.target_value" class="input" :placeholder="form.target_type === 'group' ? 'production' : '42'" />
            </div>
          </div>

          <div>
            <label class="label">Wochentage (0 = Montag, 6 = Sonntag)</label>
            <div class="flex gap-1.5 mt-1">
              <label
                v-for="(d, i) in DAY_LABELS"
                :key="i"
                class="flex-1 text-center py-2 rounded-lg text-xs font-bold cursor-pointer transition-colors select-none"
                :class="selectedDays.includes(String(i))
                  ? 'bg-ks-600 text-white'
                  : 'bg-gray-100 dark:bg-slate-700 text-gray-500 dark:text-slate-400 hover:bg-gray-200 dark:hover:bg-slate-600'"
              >
                <input type="checkbox" :value="String(i)" v-model="selectedDays" class="sr-only" />
                {{ d }}
              </label>
            </div>
          </div>

          <div class="grid grid-cols-2 gap-3">
            <div>
              <label class="label">Startzeit (UTC)</label>
              <input v-model="form.start_time" class="input" type="time" />
            </div>
            <div>
              <label class="label">Endzeit (UTC)</label>
              <input v-model="form.end_time" class="input" type="time" />
            </div>
          </div>

          <label class="flex items-center gap-2 text-sm text-gray-700 dark:text-gray-300 cursor-pointer">
            <input type="checkbox" v-model="formEnabled" />
            Fenster aktiviert
          </label>
        </div>

        <div class="flex gap-3 mt-6 justify-end">
          <button class="btn-ghost" @click="modal.open = false">Abbrechen</button>
          <button class="btn-primary" :disabled="!form.name" @click="save">Speichern</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { maintenanceApi } from '../api/index.js'

const DAY_LABELS = ['Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa', 'So']

const windows = ref([])
const loading = ref(true)
const modal = reactive({ open: false, id: null })
const form = reactive({ name: '', target_type: 'all', target_value: '', start_time: '02:00', end_time: '04:00' })
const selectedDays = ref(['1', '2', '3', '4', '5'])
const formEnabled = ref(true)

async function fetchAll() {
  loading.value = true
  try {
    const { data } = await maintenanceApi.list()
    windows.value = data
  } finally {
    loading.value = false
  }
}

function isDay(w, i) {
  return w.weekdays.split(',').map(d => d.trim()).includes(String(i))
}

function openCreate() {
  Object.assign(form, { name: '', target_type: 'all', target_value: '', start_time: '02:00', end_time: '04:00' })
  selectedDays.value = ['1', '2', '3', '4', '5']
  formEnabled.value = true
  modal.id = null
  modal.open = true
}

function openEdit(w) {
  Object.assign(form, {
    name: w.name, target_type: w.target_type,
    target_value: w.target_value || '',
    start_time: w.start_time, end_time: w.end_time,
  })
  selectedDays.value = w.weekdays.split(',').map(d => d.trim())
  formEnabled.value = !!w.enabled
  modal.id = w.id
  modal.open = true
}

async function save() {
  const payload = {
    ...form,
    weekdays: [...selectedDays.value].sort().join(','),
    enabled: formEnabled.value ? 1 : 0,
    target_value: form.target_type === 'all' ? null : form.target_value || null,
  }
  if (modal.id) await maintenanceApi.update(modal.id, payload)
  else await maintenanceApi.create(payload)
  modal.open = false
  await fetchAll()
}

async function remove(w) {
  if (!confirm(`Wartungsfenster „${w.name}" löschen?`)) return
  await maintenanceApi.remove(w.id)
  await fetchAll()
}

function targetLabel(w) {
  if (w.target_type === 'all') return 'Alle Hosts'
  if (w.target_type === 'group') return `Gruppe: ${w.target_value}`
  return `Host-ID: ${w.target_value}`
}

onMounted(fetchAll)
</script>
