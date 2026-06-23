<template>
  <Teleport to="body">
    <div
      v-if="show"
      class="fixed inset-0 z-[60] bg-gray-900/70 flex items-center justify-center p-4"
      @click.self="$emit('close')"
    >
      <div class="bg-white dark:bg-slate-800 rounded-2xl shadow-2xl ring-1 ring-gray-200 dark:ring-slate-700 w-full max-w-2xl overflow-hidden flex flex-col" style="max-height: 85vh">
        <!-- Header -->
        <div class="flex items-center justify-between px-5 py-3.5 border-b border-gray-200 dark:border-slate-700 bg-gray-50 dark:bg-slate-900/50 flex-shrink-0">
          <div>
            <h3 class="font-bold text-gray-800 dark:text-gray-100">System-Facts</h3>
            <p class="text-xs text-gray-400 dark:text-slate-500">{{ host?.hostname }} · {{ host?.ip }}</p>
          </div>
          <button @click="$emit('close')" class="text-gray-400 hover:text-gray-600 dark:hover:text-gray-200 p-1">
            <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"/>
            </svg>
          </button>
        </div>

        <!-- Content -->
        <div class="flex-1 overflow-y-auto p-5">
          <div v-if="loading" class="flex items-center justify-center py-16 text-gray-400 dark:text-slate-500 gap-3">
            <svg class="animate-spin w-8 h-8 text-ks-600" fill="none" viewBox="0 0 24 24">
              <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"/>
              <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"/>
            </svg>
            Verbinde mit {{ host?.hostname }}…
          </div>
          <div v-else-if="error" class="text-center py-10">
            <p class="font-medium text-red-500 dark:text-red-400">Verbindung fehlgeschlagen</p>
            <p class="text-sm mt-1 text-gray-400 dark:text-slate-500">{{ error }}</p>
          </div>
          <div v-else-if="facts" class="space-y-4">
            <!-- OS / System -->
            <div class="grid grid-cols-2 gap-3">
              <div class="bg-gray-50 dark:bg-slate-900/60 rounded-xl p-3">
                <div class="text-xs text-gray-400 dark:text-slate-500 mb-1">Betriebssystem</div>
                <div class="text-sm font-semibold text-gray-800 dark:text-gray-100">{{ facts.os_release }}</div>
                <div class="text-xs text-gray-400 dark:text-slate-500 mt-0.5 font-mono">{{ facts.kernel }} · {{ facts.arch }}</div>
              </div>
              <div class="bg-gray-50 dark:bg-slate-900/60 rounded-xl p-3">
                <div class="text-xs text-gray-400 dark:text-slate-500 mb-1">CPU</div>
                <div class="text-sm font-semibold text-gray-800 dark:text-gray-100 truncate">{{ facts.cpu_model || 'Unbekannt' }}</div>
                <div class="text-xs text-gray-400 dark:text-slate-500 mt-0.5">{{ facts.cpu_cores }} Cores · Load {{ facts.load_avg }}</div>
              </div>
            </div>

            <!-- RAM -->
            <div class="bg-gray-50 dark:bg-slate-900/60 rounded-xl p-3">
              <div class="flex items-center justify-between mb-2">
                <span class="text-xs text-gray-400 dark:text-slate-500">Arbeitsspeicher (RAM)</span>
                <span class="text-xs font-mono text-gray-600 dark:text-gray-300">{{ facts.memory.used_mb }} / {{ facts.memory.total_mb }} MB</span>
              </div>
              <div class="w-full bg-gray-200 dark:bg-slate-700 rounded-full h-2.5">
                <div
                  class="h-2.5 rounded-full transition-all duration-500"
                  :class="ramPct > 85 ? 'bg-red-500' : ramPct > 65 ? 'bg-amber-400' : 'bg-green-500'"
                  :style="{ width: ramPct + '%' }"
                />
              </div>
              <div class="text-xs text-gray-400 dark:text-slate-500 mt-1.5">{{ ramPct }}% belegt · {{ facts.memory.free_mb }} MB frei</div>
            </div>

            <!-- Disk -->
            <div class="bg-gray-50 dark:bg-slate-900/60 rounded-xl p-3">
              <div class="flex items-center justify-between mb-2">
                <span class="text-xs text-gray-400 dark:text-slate-500">Festplatte (/)</span>
                <span class="text-xs font-mono text-gray-600 dark:text-gray-300">{{ facts.disk.used }} / {{ facts.disk.size }}</span>
              </div>
              <div class="w-full bg-gray-200 dark:bg-slate-700 rounded-full h-2.5">
                <div
                  class="h-2.5 rounded-full transition-all duration-500"
                  :class="diskPct > 85 ? 'bg-red-500' : diskPct > 65 ? 'bg-amber-400' : 'bg-green-500'"
                  :style="{ width: diskPct + '%' }"
                />
              </div>
              <div class="text-xs text-gray-400 dark:text-slate-500 mt-1.5">{{ facts.disk.percent }} belegt · {{ facts.disk.avail }} frei</div>
            </div>

            <!-- Packages + Uptime -->
            <div class="grid grid-cols-2 gap-3">
              <div class="bg-gray-50 dark:bg-slate-900/60 rounded-xl p-3">
                <div class="text-xs text-gray-400 dark:text-slate-500 mb-1">Pakete ({{ facts.packages.manager }})</div>
                <div class="text-3xl font-bold text-gray-800 dark:text-gray-100">{{ facts.packages.total }}</div>
                <div class="text-xs mt-1.5">
                  <span :class="facts.packages.upgradable > 0 ? 'text-amber-600 dark:text-amber-400 font-semibold' : 'text-green-600 dark:text-green-400'">
                    {{ facts.packages.upgradable > 0 ? `${facts.packages.upgradable} Updates verfügbar` : '✓ Alles aktuell' }}
                  </span>
                </div>
              </div>
              <div class="bg-gray-50 dark:bg-slate-900/60 rounded-xl p-3">
                <div class="text-xs text-gray-400 dark:text-slate-500 mb-1">Laufzeit</div>
                <div class="text-sm font-semibold text-gray-800 dark:text-gray-100">{{ facts.uptime }}</div>
              </div>
            </div>
          </div>
        </div>

        <!-- Footer -->
        <div class="px-5 py-3 border-t border-gray-200 dark:border-slate-700 flex justify-between items-center flex-shrink-0">
          <span class="text-xs text-gray-400 dark:text-slate-500">Live via SSH</span>
          <div class="flex gap-2">
            <button class="btn-ghost text-sm" :disabled="loading" @click="load">Aktualisieren</button>
            <button class="btn-ghost text-sm" @click="$emit('close')">Schließen</button>
          </div>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import { factsApi } from '../api/index.js'

const props = defineProps({ show: Boolean, host: Object })
defineEmits(['close'])

const facts = ref(null)
const loading = ref(false)
const error = ref('')

const ramPct = computed(() => {
  if (!facts.value?.memory?.total_mb) return 0
  return Math.round((facts.value.memory.used_mb / facts.value.memory.total_mb) * 100)
})

const diskPct = computed(() => {
  if (!facts.value?.disk?.percent) return 0
  return parseInt(facts.value.disk.percent) || 0
})

watch(() => props.show, (val) => {
  if (val && props.host) load()
  else { facts.value = null; error.value = '' }
})

async function load() {
  loading.value = true
  error.value = ''
  facts.value = null
  try {
    const { data } = await factsApi.collect(props.host.id)
    facts.value = data
  } catch (e) {
    error.value = e.response?.data?.detail ?? 'Verbindung fehlgeschlagen'
  } finally {
    loading.value = false
  }
}
</script>
