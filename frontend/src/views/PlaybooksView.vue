<template>
  <div>
    <!-- Header + Tab-Switch -->
    <div class="flex items-center justify-between mb-5">
      <div>
        <h1 class="text-xl font-bold text-gray-900 dark:text-white">Playbooks</h1>
        <p class="text-sm text-gray-500 dark:text-slate-400 mt-0.5">Ansible-Playbooks verwalten und ausführen.</p>
      </div>
      <button v-if="tab === 'custom'" class="btn-primary text-sm" @click="openCreate">+ Neues Playbook</button>
    </div>

    <!-- Tabs -->
    <div class="flex gap-1 mb-5 border-b border-gray-200 dark:border-slate-700">
      <button
        class="tab-btn"
        :class="tab === 'custom' ? 'tab-active' : 'tab-inactive'"
        @click="tab = 'custom'"
      >Eigene Playbooks</button>
      <button
        class="tab-btn"
        :class="tab === 'files' ? 'tab-active' : 'tab-inactive'"
        @click="tab = 'files'; loadFiles()"
      >Ansible-Verzeichnis</button>
    </div>

    <!-- ── Tab: Eigene Playbooks ── -->
    <div v-if="tab === 'custom'">
      <div v-if="loading" class="text-gray-400 dark:text-slate-500 text-sm">Laden…</div>
      <div v-else-if="!playbooks.length" class="card text-center py-12">
        <p class="text-gray-400 dark:text-slate-500 text-sm">Noch keine Playbooks vorhanden.</p>
        <p class="text-gray-400 dark:text-slate-500 text-xs mt-1">Mit „+ Neues Playbook" beginnen oder YAML einfügen.</p>
      </div>
      <div class="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
        <div v-for="pb in playbooks" :key="pb.id" class="card hover:shadow-md transition-shadow flex flex-col gap-3">
          <div class="flex-1">
            <div class="font-semibold text-gray-800 dark:text-slate-100">{{ pb.name }}</div>
            <div v-if="pb.description" class="text-sm text-gray-500 dark:text-slate-400 mt-0.5">{{ pb.description }}</div>
            <div v-if="pb.tags" class="flex flex-wrap gap-1 mt-2">
              <span v-for="t in pb.tags.split(',')" :key="t" class="badge bg-ks-100 dark:bg-ks-900 text-ks-700 dark:text-ks-300">
                {{ t.trim() }}
              </span>
            </div>
          </div>
          <div class="text-xs text-gray-400 dark:text-slate-500">Erstellt {{ fmtDate(pb.created_at) }}</div>
          <div class="flex gap-2 flex-wrap">
            <button class="btn-primary text-xs py-1 px-3" @click="openRun(pb)">▶ Ausführen</button>
            <button class="btn-ghost text-xs py-1 px-3" @click="openEdit(pb)">Bearbeiten</button>
            <button class="btn-ghost text-xs py-1 px-3" :disabled="lint.id === pb.id && lint.loading" @click="runLint(pb)">
              {{ lint.id === pb.id && lint.loading ? '…' : '✓ Lint' }}
            </button>
            <button class="btn-danger text-xs py-1 px-3 ml-auto" @click="remove(pb)">Löschen</button>
          </div>
          <!-- Lint-Ergebnis -->
          <div v-if="lint.id === pb.id && lint.output !== null"
            class="mt-1 rounded-lg p-2 text-xs font-mono whitespace-pre-wrap max-h-40 overflow-y-auto"
            :class="lint.ok ? 'bg-green-50 dark:bg-green-900/20 text-green-700 dark:text-green-300' : 'bg-red-50 dark:bg-red-900/20 text-red-700 dark:text-red-300'">
            {{ lint.ok ? '✓ Keine Fehler' : lint.output }}
          </div>
        </div>
      </div>
    </div>

    <!-- ── Tab: Ansible-Verzeichnis ── -->
    <div v-if="tab === 'files'">
      <div v-if="filesLoading" class="text-gray-400 dark:text-slate-500 text-sm">Lade Ansible-Verzeichnis…</div>
      <div v-else class="flex gap-4 min-h-[520px]">

        <!-- File tree -->
        <div class="w-64 flex-shrink-0 bg-white dark:bg-slate-800 rounded-xl ring-1 ring-gray-200 dark:ring-slate-700 overflow-y-auto">
          <div v-for="(files, cat) in fileTree" :key="cat">
            <div
              v-if="files.length"
              class="px-3 py-1.5 text-[10px] uppercase tracking-widest font-semibold text-gray-400 dark:text-slate-500 border-b border-gray-100 dark:border-slate-700 sticky top-0 bg-white dark:bg-slate-800"
            >
              {{ CAT_LABELS[cat] ?? cat }}
            </div>
            <button
              v-for="f in files"
              :key="f.path"
              class="w-full text-left px-3 py-1.5 text-xs font-mono truncate hover:bg-gray-50 dark:hover:bg-slate-700/50 transition-colors"
              :class="selectedFile?.path === f.path
                ? 'bg-ks-50 dark:bg-ks-900/30 text-ks-700 dark:text-ks-300 font-semibold'
                : 'text-gray-700 dark:text-slate-300'"
              :title="f.path"
              @click="openFile(f)"
            >
              {{ f.name }}
              <span class="ml-1 text-gray-300 dark:text-slate-600 text-[10px]">{{ pathDir(f.path) }}</span>
            </button>
          </div>
        </div>

        <!-- Editor panel -->
        <div class="flex-1 flex flex-col bg-white dark:bg-slate-800 rounded-xl ring-1 ring-gray-200 dark:ring-slate-700 overflow-hidden">
          <div v-if="!selectedFile" class="flex-1 flex items-center justify-center text-gray-400 dark:text-slate-500 text-sm">
            Datei links auswählen
          </div>
          <template v-else>
            <div class="flex items-center justify-between px-4 py-2.5 border-b border-gray-100 dark:border-slate-700 flex-shrink-0">
              <span class="text-xs font-mono text-gray-600 dark:text-slate-300">{{ selectedFile.path }}</span>
              <div class="flex items-center gap-2">
                <span class="text-[11px] text-gray-400 dark:text-slate-500">
                  {{ selectedFile.size }} Bytes · {{ fmtDate(selectedFile.modified) }}
                </span>
                <template v-if="!editing">
                  <button class="btn-ghost text-xs py-0.5 px-2" @click="startEdit">Bearbeiten</button>
                </template>
                <template v-else>
                  <button class="btn-ghost text-xs py-0.5 px-2" @click="cancelEdit">Abbrechen</button>
                  <button class="btn-primary text-xs py-0.5 px-2" :disabled="saving" @click="saveFile">
                    {{ saving ? 'Speichert…' : 'Speichern' }}
                  </button>
                </template>
              </div>
            </div>
            <div v-if="fileError" class="px-4 py-2 bg-red-50 dark:bg-red-900/20 text-red-700 dark:text-red-400 text-xs border-b border-red-100 dark:border-red-900/30">
              {{ fileError }}
            </div>
            <div v-if="contentLoading" class="flex-1 flex items-center justify-center text-gray-400 dark:text-slate-500 text-sm">
              Lade Inhalt…
            </div>
            <textarea
              v-else
              v-model="fileContent"
              class="flex-1 w-full resize-none font-mono text-xs bg-transparent text-gray-800 dark:text-slate-100 p-4 focus:outline-none"
              :readonly="!editing"
              :class="editing ? 'bg-white dark:bg-slate-800' : 'bg-gray-50 dark:bg-slate-900/50 cursor-default'"
              spellcheck="false"
            />
          </template>
        </div>
      </div>
    </div>

    <!-- ── Edit / Create Modal (eigene Playbooks) ── -->
    <div v-if="modal.open" class="fixed inset-0 bg-gray-900/60 flex items-center justify-center z-50 px-4">
      <div class="bg-white dark:bg-slate-800 rounded-2xl shadow-2xl ring-1 ring-gray-200 dark:ring-slate-700 w-full max-w-2xl flex flex-col" style="max-height: 88vh">
        <div class="px-5 py-4 border-b border-gray-200 dark:border-slate-700 flex-shrink-0">
          <h2 class="text-lg font-bold text-ks-600 dark:text-ks-300">{{ modal.id ? 'Playbook bearbeiten' : 'Neues Playbook' }}</h2>
        </div>
        <div class="flex-1 overflow-y-auto p-5 space-y-3">
          <div>
            <label class="label">Name</label>
            <input v-model="form.name" class="input" placeholder="z.B. deploy-nginx" />
          </div>
          <div>
            <label class="label">Beschreibung (optional)</label>
            <input v-model="form.description" class="input" placeholder="Kurze Beschreibung was dieses Playbook tut" />
          </div>
          <div>
            <label class="label">Tags (kommagetrennt, optional)</label>
            <input v-model="form.tags" class="input" placeholder="nginx, webserver, deploy" />
          </div>
          <div>
            <label class="label">Playbook YAML</label>
            <textarea
              v-model="form.content"
              class="input font-mono text-xs resize-y"
              style="min-height: 240px; height: 300px;"
              placeholder="---&#10;- name: Mein Playbook&#10;  hosts: all&#10;  tasks:&#10;    - name: Ping&#10;      ansible.builtin.ping:"
              spellcheck="false"
            />
          </div>
        </div>
        <div class="px-5 py-4 border-t border-gray-100 dark:border-slate-700 flex gap-3 justify-end flex-shrink-0">
          <button class="btn-ghost" @click="modal.open = false">Abbrechen</button>
          <button class="btn-primary" :disabled="!form.name || !form.content" @click="save">Speichern</button>
        </div>
      </div>
    </div>

    <!-- ── Run Modal ── -->
    <div v-if="runModal.open" class="fixed inset-0 bg-gray-900/60 flex items-center justify-center z-50 px-4">
      <div class="bg-white dark:bg-slate-800 rounded-2xl shadow-2xl ring-1 ring-gray-200 dark:ring-slate-700 w-full max-w-md p-6">
        <h2 class="text-lg font-bold text-ks-600 dark:text-ks-300 mb-1">Playbook ausführen</h2>
        <p class="text-sm text-gray-500 dark:text-slate-400 mb-5 font-mono">{{ runModal.playbook?.name }}</p>
        <div class="space-y-3">
          <div>
            <label class="label">Ziel</label>
            <select v-model="runForm.target_type" class="input">
              <option value="all">Alle Hosts</option>
              <option value="group">Gruppe</option>
              <option value="host">Einzelner Host</option>
            </select>
          </div>
          <div v-if="runForm.target_type === 'group'">
            <label class="label">Gruppenname</label>
            <input v-model="runForm.target_value" class="input" placeholder="production" />
          </div>
          <div v-if="runForm.target_type === 'host'">
            <label class="label">Host auswählen</label>
            <select v-model="runForm.target_value" class="input">
              <option v-for="h in hosts" :key="h.id" :value="String(h.id)">{{ h.hostname }} ({{ h.ip }})</option>
            </select>
          </div>
          <label class="flex items-center gap-2 text-sm text-gray-700 dark:text-gray-300 cursor-pointer pt-1">
            <input type="checkbox" v-model="runForm.dry_run" />
            Dry-Run (--check, keine Änderungen)
          </label>
        </div>
        <div v-if="runModal.error" class="mt-3 text-sm text-red-600 dark:text-red-400">{{ runModal.error }}</div>
        <div class="flex gap-3 mt-5 justify-end">
          <button class="btn-ghost" @click="runModal.open = false">Abbrechen</button>
          <button class="btn-primary" :disabled="runModal.running" @click="execRun">
            {{ runModal.running ? 'Startet…' : '▶ Ausführen' }}
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { playbooksApi, hostsApi, ansibleFilesApi } from '../api/index.js'
const lint = reactive({ id: null, loading: false, ok: false, output: null })

const router = useRouter()

// ── Eigene Playbooks ──────────────────────────────────────────────────────────
const tab       = ref('custom')
const playbooks = ref([])
const hosts     = ref([])
const loading   = ref(true)

const modal   = reactive({ open: false, id: null })
const form    = reactive({ name: '', description: '', content: '', tags: '' })
const runModal = reactive({ open: false, playbook: null, running: false, error: '' })
const runForm  = reactive({ target_type: 'all', target_value: '', dry_run: false })

async function fetchAll() {
  loading.value = true
  try {
    const [pb, h] = await Promise.all([playbooksApi.list(), hostsApi.list()])
    playbooks.value = pb.data
    hosts.value = h.data
  } finally {
    loading.value = false
  }
}

function openCreate() {
  Object.assign(form, {
    name: '', description: '', tags: '',
    content: '---\n- name: Mein Playbook\n  hosts: all\n  tasks:\n    - name: Ping\n      ansible.builtin.ping:\n',
  })
  modal.id = null
  modal.open = true
}

async function openEdit(pb) {
  Object.assign(form, { name: pb.name, description: pb.description || '', tags: pb.tags || '', content: '' })
  modal.id = pb.id
  modal.open = true
  const { data } = await playbooksApi.get(pb.id)
  form.content = data.content
}

async function save() {
  if (modal.id) await playbooksApi.update(modal.id, { ...form })
  else await playbooksApi.create({ ...form })
  modal.open = false
  await fetchAll()
}

async function remove(pb) {
  if (!confirm(`Playbook „${pb.name}" löschen?`)) return
  await playbooksApi.remove(pb.id)
  await fetchAll()
}

async function runLint(pb) {
  lint.id = pb.id; lint.loading = true; lint.output = null
  try {
    const { data } = await playbooksApi.lint(pb.id)
    lint.ok = data.ok; lint.output = data.output || ''
  } catch (e) {
    lint.ok = false; lint.output = e.response?.data?.detail ?? 'Fehler'
  } finally { lint.loading = false }
}

function openRun(pb) {
  runModal.playbook = pb
  runModal.error = ''
  Object.assign(runForm, { target_type: 'all', target_value: '', dry_run: false })
  runModal.open = true
}

async function execRun() {
  runModal.running = true
  runModal.error = ''
  try {
    await playbooksApi.run(runModal.playbook.id, {
      target_type: runForm.target_type,
      target_value: runForm.target_value || null,
      dry_run: runForm.dry_run,
    })
    runModal.open = false
    router.push('/jobs')
  } catch (e) {
    runModal.error = e.response?.data?.detail ?? 'Fehler beim Starten'
  } finally {
    runModal.running = false
  }
}

// ── Ansible-Verzeichnis ───────────────────────────────────────────────────────
const CAT_LABELS = {
  playbooks: 'Playbooks',
  roles:     'Roles',
  inventory: 'Inventory',
  other:     'Sonstige',
}

const fileTree      = ref({})
const filesLoading  = ref(false)
const selectedFile  = ref(null)
const fileContent   = ref('')
const contentLoading = ref(false)
const editing       = ref(false)
const saving        = ref(false)
const fileError     = ref('')
let   _origContent  = ''

async function loadFiles() {
  if (Object.keys(fileTree.value).length) return
  filesLoading.value = true
  try {
    const { data } = await ansibleFilesApi.list()
    fileTree.value = data
  } finally {
    filesLoading.value = false
  }
}

async function openFile(f) {
  if (editing.value && !confirm('Nicht gespeicherte Änderungen verwerfen?')) return
  selectedFile.value  = f
  editing.value       = false
  fileError.value     = ''
  fileContent.value   = ''
  contentLoading.value = true
  try {
    const { data } = await ansibleFilesApi.read(f.path)
    fileContent.value = data.content
    _origContent      = data.content
  } catch (e) {
    fileError.value = e.response?.data?.detail ?? 'Lesefehler'
  } finally {
    contentLoading.value = false
  }
}

function startEdit() {
  editing.value   = true
  fileError.value = ''
}

function cancelEdit() {
  fileContent.value = _origContent
  editing.value     = false
  fileError.value   = ''
}

async function saveFile() {
  saving.value    = true
  fileError.value = ''
  try {
    await ansibleFilesApi.write(selectedFile.value.path, fileContent.value)
    _origContent  = fileContent.value
    editing.value = false
    // Update modified timestamp in tree
    const now = new Date().toISOString().replace(/\.\d{3}Z$/, 'Z')
    for (const files of Object.values(fileTree.value)) {
      const entry = files.find(f => f.path === selectedFile.value.path)
      if (entry) { entry.modified = now; entry.size = new Blob([fileContent.value]).size }
    }
  } catch (e) {
    fileError.value = e.response?.data?.detail ?? 'Speicherfehler'
  } finally {
    saving.value = false
  }
}

function pathDir(path) {
  const parts = path.split('/')
  return parts.length > 1 ? parts.slice(0, -1).join('/') : ''
}

function fmtDate(iso) {
  return new Date(iso).toLocaleString('de-DE')
}

onMounted(fetchAll)
</script>

<style scoped>
.tab-btn    { @apply px-4 py-2 text-sm font-medium border-b-2 -mb-px transition-colors; }
.tab-active { @apply border-ks-600 text-ks-600 dark:border-ks-400 dark:text-ks-400; }
.tab-inactive { @apply border-transparent text-gray-500 hover:text-gray-700 dark:text-slate-400 dark:hover:text-slate-200; }
</style>
