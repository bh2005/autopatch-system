<template>
  <div class="flex gap-4 h-[calc(100vh-5rem)]">

    <!-- Left: file list -->
    <div class="w-64 flex-shrink-0 flex flex-col gap-3">
      <div class="flex items-center justify-between">
        <h1 class="text-xl font-bold text-gray-900 dark:text-white">Handbücher</h1>
        <label v-if="auth.isAdmin" class="btn-primary text-xs py-1 px-2 cursor-pointer" title="Eigene HTML-Datei hochladen">
          + Upload
          <input type="file" accept=".html,.htm" class="sr-only" @change="upload" ref="fileInput" />
        </label>
      </div>

      <div class="bg-white dark:bg-slate-800 rounded-xl ring-1 ring-gray-200 dark:ring-slate-700 overflow-hidden flex-1 overflow-y-auto">
        <div v-if="!manuals.length" class="p-5 text-sm text-gray-400 dark:text-slate-500 text-center">
          Noch keine Handbücher vorhanden.
        </div>

        <!-- Group: docs -->
        <template v-if="docManuals.length">
          <div class="px-3 py-1.5 text-[10px] font-semibold uppercase tracking-wider text-gray-400 dark:text-slate-500 bg-gray-50 dark:bg-slate-900/40 border-b border-gray-100 dark:border-slate-700">
            Dokumentation
          </div>
          <div
            v-for="m in docManuals"
            :key="m.name"
            class="group flex items-center gap-2 px-3 py-2.5 border-b border-gray-100 dark:border-slate-700 last:border-0 cursor-pointer transition-colors"
            :class="selected?.name === m.name
              ? 'bg-ks-50 dark:bg-ks-900/20'
              : 'hover:bg-gray-50 dark:hover:bg-slate-700/40'"
            @click="open(m)"
          >
            <svg class="w-4 h-4 flex-shrink-0 text-ks-500 dark:text-ks-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z"/>
            </svg>
            <div class="flex-1 min-w-0">
              <div class="text-sm font-medium text-gray-800 dark:text-slate-100 truncate">{{ m.name.replace(/\.html?$/i, '') }}</div>
              <div class="text-xs text-gray-400 dark:text-slate-500">{{ fmtSize(m.size) }}</div>
            </div>
          </div>
        </template>

        <!-- Group: uploads -->
        <template v-if="uploadManuals.length">
          <div class="px-3 py-1.5 text-[10px] font-semibold uppercase tracking-wider text-gray-400 dark:text-slate-500 bg-gray-50 dark:bg-slate-900/40 border-b border-gray-100 dark:border-slate-700" :class="docManuals.length ? 'border-t border-gray-100 dark:border-slate-700' : ''">
            Eigene Handbücher
          </div>
          <div
            v-for="m in uploadManuals"
            :key="m.name"
            class="group flex items-center gap-2 px-3 py-2.5 border-b border-gray-100 dark:border-slate-700 last:border-0 cursor-pointer transition-colors"
            :class="selected?.name === m.name
              ? 'bg-ks-50 dark:bg-ks-900/20'
              : 'hover:bg-gray-50 dark:hover:bg-slate-700/40'"
            @click="open(m)"
          >
            <svg class="w-4 h-4 flex-shrink-0 text-gray-400 dark:text-slate-500" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z"/>
            </svg>
            <div class="flex-1 min-w-0">
              <div class="text-sm font-medium text-gray-800 dark:text-slate-100 truncate">{{ m.name }}</div>
              <div class="text-xs text-gray-400 dark:text-slate-500">{{ fmtSize(m.size) }}</div>
            </div>
            <button
              v-if="auth.isAdmin"
              class="opacity-0 group-hover:opacity-100 p-1 rounded text-gray-400 hover:text-red-600 dark:hover:text-red-400 hover:bg-red-50 dark:hover:bg-red-900/20 transition-all flex-shrink-0"
              title="Löschen"
              @click.stop="remove(m)"
            >
              <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                  d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16"/>
              </svg>
            </button>
          </div>
        </template>
      </div>
    </div>

    <!-- Right: content pane -->
    <div class="flex-1 bg-white dark:bg-slate-800 rounded-xl ring-1 ring-gray-200 dark:ring-slate-700 overflow-hidden flex flex-col">
      <div v-if="loading" class="flex-1 flex items-center justify-center text-gray-400 dark:text-slate-500 gap-3">
        <div class="w-6 h-6 border-2 border-ks-500 border-t-transparent rounded-full animate-spin"></div>
        <span class="text-sm">Lädt…</span>
      </div>
      <div v-else-if="!selected" class="flex-1 flex flex-col items-center justify-center text-gray-300 dark:text-slate-600 gap-3">
        <svg class="w-12 h-12" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5"
            d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z"/>
        </svg>
        <div class="text-sm">Handbuch auswählen</div>
      </div>
      <iframe
        v-else-if="blobUrl"
        :src="blobUrl"
        class="flex-1 w-full border-0"
        title="Handbuch"
      />
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { manualsApi } from '../api/index.js'
import { useAuthStore } from '../stores/auth.js'

const auth      = useAuthStore()
const manuals   = ref([])
const selected  = ref(null)
const blobUrl   = ref('')
const loading   = ref(false)
const fileInput = ref(null)

let _currentBlob = null
function _revoke() { if (_currentBlob) { URL.revokeObjectURL(_currentBlob); _currentBlob = null } }
onUnmounted(_revoke)

const docManuals    = computed(() => manuals.value.filter(m => m.source === 'docs'))
const uploadManuals = computed(() => manuals.value.filter(m => m.source === 'upload'))

function fmtSize(bytes) {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`
}

async function open(m) {
  selected.value = m
  _revoke()
  blobUrl.value = ''
  loading.value = true
  try {
    const { data } = await manualsApi.content(m.name)
    const blob = new Blob([data.content], { type: 'text/html; charset=utf-8' })
    _currentBlob = URL.createObjectURL(blob)
    blobUrl.value = _currentBlob
  } finally {
    loading.value = false
  }
}

async function upload(e) {
  const file = e.target.files?.[0]
  if (!file) return
  await manualsApi.upload(file)
  if (fileInput.value) fileInput.value.value = ''
  await load()
}

async function remove(m) {
  if (!confirm(`Handbuch "${m.name}" löschen?`)) return
  if (selected.value?.name === m.name) { selected.value = null; _revoke(); blobUrl.value = '' }
  await manualsApi.remove(m.name)
  await load()
}

async function load() {
  const { data } = await manualsApi.list()
  manuals.value = data
}

onMounted(load)
</script>
