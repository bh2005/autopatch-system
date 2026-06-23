<template>
  <Teleport to="body">
    <div
      v-if="show"
      class="fixed inset-0 z-[70] flex items-start justify-center pt-[18vh] px-4"
      @click.self="$emit('close')"
    >
      <div class="absolute inset-0 bg-gray-900/70" @click="$emit('close')" />
      <div class="relative w-full max-w-2xl bg-white dark:bg-slate-800 rounded-2xl shadow-2xl ring-1 ring-gray-200 dark:ring-slate-700 overflow-hidden">
        <!-- Input -->
        <div class="flex items-center gap-3 px-4 py-3.5 border-b border-gray-200 dark:border-slate-700">
          <svg class="w-5 h-5 text-gray-400 dark:text-slate-400 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z"/>
          </svg>
          <input
            ref="inputRef"
            v-model="query"
            class="flex-1 bg-transparent text-gray-800 dark:text-gray-100 placeholder-gray-400 dark:placeholder-slate-500 outline-none text-base"
            placeholder="Hosts, Jobs oder Audit-Einträge suchen…"
            @keydown.esc="$emit('close')"
          />
          <kbd class="hidden sm:inline text-xs text-gray-400 dark:text-slate-500 bg-gray-100 dark:bg-slate-700 px-1.5 py-0.5 rounded">Esc</kbd>
        </div>

        <!-- Results -->
        <div class="max-h-[22rem] overflow-y-auto">
          <div v-if="loading" class="flex items-center justify-center py-10 text-gray-400 dark:text-slate-500 text-sm gap-2">
            <svg class="animate-spin w-4 h-4" fill="none" viewBox="0 0 24 24">
              <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"/>
              <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"/>
            </svg>
            Suche…
          </div>
          <div v-else-if="query.length > 0 && totalResults === 0" class="py-10 text-center text-gray-400 dark:text-slate-500 text-sm">
            Keine Ergebnisse für „{{ query }}"
          </div>
          <div v-else-if="!query" class="py-8 text-center text-gray-400 dark:text-slate-500 text-xs">
            Tipp eingeben um zu suchen
          </div>
          <template v-else>
            <!-- Hosts -->
            <section v-if="results.hosts?.length">
              <div class="px-4 py-1.5 text-[11px] font-semibold text-gray-400 dark:text-slate-500 uppercase tracking-wider bg-gray-50 dark:bg-slate-900/40">Hosts</div>
              <button
                v-for="h in results.hosts"
                :key="`h${h.id}`"
                class="w-full flex items-center gap-3 px-4 py-2.5 hover:bg-ks-50 dark:hover:bg-slate-700 transition-colors text-left"
                @click="navigate('/hosts')"
              >
                <span class="w-7 h-7 rounded-full bg-ks-100 dark:bg-ks-900 flex items-center justify-center text-ks-600 dark:text-ks-300 flex-shrink-0 text-xs font-bold">H</span>
                <div class="flex-1 min-w-0">
                  <div class="text-sm font-medium text-gray-800 dark:text-gray-100 truncate">{{ h.hostname }}</div>
                  <div class="text-xs text-gray-400 dark:text-slate-500">{{ h.ip }} · {{ h.os_type }}</div>
                </div>
                <span class="badge flex-shrink-0" :class="statusBadge(h.status)">{{ h.status }}</span>
              </button>
            </section>

            <!-- Jobs -->
            <section v-if="results.jobs?.length">
              <div class="px-4 py-1.5 text-[11px] font-semibold text-gray-400 dark:text-slate-500 uppercase tracking-wider bg-gray-50 dark:bg-slate-900/40">Patch-Jobs</div>
              <button
                v-for="j in results.jobs"
                :key="`j${j.id}`"
                class="w-full flex items-center gap-3 px-4 py-2.5 hover:bg-ks-50 dark:hover:bg-slate-700 transition-colors text-left"
                @click="navigate('/jobs')"
              >
                <span class="w-7 h-7 rounded-full bg-blue-100 dark:bg-blue-900/60 flex items-center justify-center text-blue-600 dark:text-blue-300 flex-shrink-0 text-xs font-bold">J</span>
                <div class="flex-1 min-w-0">
                  <div class="text-sm font-medium text-gray-800 dark:text-gray-100 truncate">{{ j.name }}</div>
                  <div class="text-xs text-gray-400 dark:text-slate-500">{{ fmtDate(j.created_at) }}</div>
                </div>
                <span class="badge flex-shrink-0" :class="jobBadge(j.status)">{{ j.status }}</span>
              </button>
            </section>

            <!-- Audit-Log -->
            <section v-if="results.logs?.length">
              <div class="px-4 py-1.5 text-[11px] font-semibold text-gray-400 dark:text-slate-500 uppercase tracking-wider bg-gray-50 dark:bg-slate-900/40">Audit-Log</div>
              <button
                v-for="l in results.logs"
                :key="`l${l.id}`"
                class="w-full flex items-center gap-3 px-4 py-2.5 hover:bg-ks-50 dark:hover:bg-slate-700 transition-colors text-left"
                @click="navigate('/auditlog')"
              >
                <span class="w-7 h-7 rounded-full bg-purple-100 dark:bg-purple-900/60 flex items-center justify-center text-purple-600 dark:text-purple-300 flex-shrink-0 text-xs font-bold">A</span>
                <div class="flex-1 min-w-0">
                  <div class="text-sm font-medium text-gray-800 dark:text-gray-100">{{ l.action }}</div>
                  <div class="text-xs text-gray-400 dark:text-slate-500 truncate">{{ l.username }} · {{ l.detail }}</div>
                </div>
                <span class="text-xs text-gray-400 dark:text-slate-500 flex-shrink-0">{{ fmtDate(l.ts) }}</span>
              </button>
            </section>
          </template>
        </div>

        <!-- Footer -->
        <div class="px-4 py-2 border-t border-gray-100 dark:border-slate-700 flex items-center gap-4 text-xs text-gray-400 dark:text-slate-500">
          <span>↵ Öffnen</span>
          <span>Esc Schließen</span>
          <span class="ml-auto">Ctrl+K</span>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup>
import { ref, watch, nextTick, computed } from 'vue'
import { useRouter } from 'vue-router'
import { searchApi } from '../api/index.js'

const props = defineProps({ show: Boolean })
const emit = defineEmits(['close'])

const router = useRouter()
const inputRef = ref(null)
const query = ref('')
const results = ref({ hosts: [], jobs: [], logs: [] })
const loading = ref(false)
let timer = null

const totalResults = computed(
  () => (results.value.hosts?.length ?? 0) + (results.value.jobs?.length ?? 0) + (results.value.logs?.length ?? 0)
)

watch(() => props.show, async (val) => {
  if (val) {
    query.value = ''
    results.value = { hosts: [], jobs: [], logs: [] }
    await nextTick()
    inputRef.value?.focus()
  }
})

watch(query, (q) => {
  clearTimeout(timer)
  if (!q.trim()) { results.value = { hosts: [], jobs: [], logs: [] }; return }
  timer = setTimeout(doSearch, 280)
})

async function doSearch() {
  loading.value = true
  try {
    const { data } = await searchApi.query(query.value)
    results.value = data
  } catch {
    results.value = { hosts: [], jobs: [], logs: [] }
  } finally {
    loading.value = false
  }
}

function navigate(path) {
  router.push(path)
  emit('close')
}

function statusBadge(s) {
  return { ok: 'bg-green-100 text-green-700', error: 'bg-red-100 text-red-700',
    reboot_required: 'bg-yellow-100 text-yellow-700', updating: 'bg-blue-100 text-blue-700',
    unknown: 'bg-gray-100 text-gray-500' }[s] ?? 'bg-gray-100 text-gray-500'
}

function jobBadge(s) {
  return { success: 'bg-green-100 text-green-700', failed: 'bg-red-100 text-red-700',
    running: 'bg-blue-100 text-blue-700', pending: 'bg-gray-100 text-gray-500',
    partial: 'bg-yellow-100 text-yellow-700' }[s] ?? 'bg-gray-100 text-gray-500'
}

function fmtDate(iso) {
  return new Date(iso).toLocaleString('de-DE')
}
</script>
