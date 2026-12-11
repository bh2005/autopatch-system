<template>
  <router-view v-if="route.meta.public" />

  <div v-else class="flex h-screen overflow-hidden bg-[#e8edf3] dark:bg-slate-900">
    <AppSidebar @open-search="paletteOpen = true" @open-help="helpOpen = true" />

    <main class="flex-1 overflow-y-auto px-8 py-7">
      <router-view />
    </main>

    <CommandPalette :show="paletteOpen" @close="paletteOpen = false" />
    <HelpPanel :open="helpOpen" @close="helpOpen = false" />
  </div>
</template>

<script setup>
import { ref, watch, onMounted, onUnmounted } from 'vue'
import { useRoute } from 'vue-router'
import AppSidebar      from './components/AppSidebar.vue'
import CommandPalette  from './components/CommandPalette.vue'
import HelpPanel       from './components/HelpPanel.vue'
import { useWsStore }    from './stores/ws.js'
import { useJobsStore }  from './stores/jobs.js'
import { useAuthStore }  from './stores/auth.js'
import { useThemeStore } from './stores/theme.js'

const route = useRoute()
const ws    = useWsStore()
const jobs  = useJobsStore()
const auth  = useAuthStore()
useThemeStore()

const paletteOpen = ref(false)
const helpOpen    = ref(false)

function onKeydown(e) {
  if (e.ctrlKey && e.key === 'k') { e.preventDefault(); paletteOpen.value = true }
  if (e.key === 'F1') { e.preventDefault(); helpOpen.value = !helpOpen.value }
}

onMounted(async () => {
  if (auth.isLoggedIn) await auth.fetchMe().catch(e => {
    if (e.response?.status === 401) auth.logout()
  })
  ws.connect()
  ws.on('job_update', jobs.handleJobUpdate)
  ws.on('job_log',    jobs.handleJobLog)
  window.addEventListener('keydown', onKeydown)
})

// Bei WS-Reconnect Jobs neu laden — stellt sicher dass Status nach Verbindungsunterbrechung aktuell ist
watch(() => ws.connected, (val, old) => {
  if (val && old === false && auth.isLoggedIn) jobs.fetchAll()
})
onUnmounted(() => {
  ws.disconnect()
  window.removeEventListener('keydown', onKeydown)
})
</script>
