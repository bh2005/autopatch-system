<template>
  <nav class="bg-ks-600 px-4 py-2.5 flex items-center gap-1 flex-wrap shadow-md">
    <!-- Logo + App-Name -->
    <router-link to="/" class="flex items-center gap-2.5 mr-4">
      <img src="/images/ap_logo.svg" alt="AutoPatch" class="h-8 w-auto rounded" />
      <div class="leading-tight">
        <div class="text-white font-bold text-base tracking-wide">AutoPatch</div>
        <div class="text-white/50 text-[10px] tracking-widest uppercase">Manager</div>
      </div>
    </router-link>

    <!-- Navigation Links -->
    <router-link
      v-for="link in visibleLinks"
      :key="link.to"
      :to="link.to"
      class="text-white/70 hover:text-white transition-colors text-sm px-2.5 py-1.5 rounded hover:bg-white/10"
      active-class="text-white bg-white/15 font-semibold"
    >
      {{ link.label }}
    </router-link>

    <!-- Right: Search + Dark Toggle + User + Logout -->
    <div class="ml-auto flex items-center gap-1.5">
      <!-- Hilfe -->
      <button
        @click="$emit('openHelp')"
        class="text-white/70 hover:text-white p-1.5 rounded hover:bg-white/10 transition-colors font-bold text-sm w-7 h-7 flex items-center justify-center"
        title="Hilfe (F1)"
      >?</button>
      <!-- Suche -->
      <button
        @click="$emit('openSearch')"
        class="text-white/70 hover:text-white p-1.5 rounded hover:bg-white/10 transition-colors"
        title="Suche (Ctrl+K)"
      >
        <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z"/>
        </svg>
      </button>
      <!-- Dark Mode Toggle -->
      <button
        @click="theme.toggle()"
        class="text-white/70 hover:text-white p-1.5 rounded hover:bg-white/10 transition-colors"
        :title="theme.isDark ? 'Light Mode' : 'Dark Mode'"
      >
        <svg v-if="theme.isDark" class="w-4 h-4" fill="currentColor" viewBox="0 0 20 20">
          <path fill-rule="evenodd" d="M10 2a1 1 0 011 1v1a1 1 0 11-2 0V3a1 1 0 011-1zm4 8a4 4 0 11-8 0 4 4 0 018 0zm-.464 4.95l.707.707a1 1 0 001.414-1.414l-.707-.707a1 1 0 00-1.414 1.414zm2.12-10.607a1 1 0 010 1.414l-.706.707a1 1 0 11-1.414-1.414l.707-.707a1 1 0 011.414 0zM17 11a1 1 0 100-2h-1a1 1 0 100 2h1zm-7 4a1 1 0 011 1v1a1 1 0 11-2 0v-1a1 1 0 011-1zM5.05 6.464A1 1 0 106.465 5.05l-.708-.707a1 1 0 00-1.414 1.414l.707.707zm1.414 8.486l-.707.707a1 1 0 01-1.414-1.414l.707-.707a1 1 0 011.414 1.414zM4 11a1 1 0 100-2H3a1 1 0 000 2h1z" clip-rule="evenodd"/>
        </svg>
        <svg v-else class="w-4 h-4" fill="currentColor" viewBox="0 0 20 20">
          <path d="M17.293 13.293A8 8 0 016.707 2.707a8.001 8.001 0 1010.586 10.586z"/>
        </svg>
      </button>

      <span class="badge hidden sm:inline ml-1" :class="roleBadge">{{ auth.user?.role }}</span>
      <span class="text-xs text-white/60 hidden md:inline">{{ auth.user?.username }}</span>
      <button
        class="text-white/70 hover:text-white text-xs bg-white/10 hover:bg-white/20 px-3 py-1.5 rounded-lg font-semibold transition-colors ml-1"
        @click="logout"
      >
        Abmelden
      </button>
    </div>
  </nav>
</template>

<script setup>
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore }  from '../stores/auth.js'
import { useThemeStore } from '../stores/theme.js'

const auth   = useAuthStore()
const theme  = useThemeStore()
const router = useRouter()

defineEmits(['openSearch'])

const allLinks = [
  { to: '/',              label: 'Dashboard',      role: null },
  { to: '/hosts',         label: 'Hosts',          role: null },
  { to: '/jobs',          label: 'Jobs',           role: null },
  { to: '/reports',       label: 'Reports',        role: null },
  { to: '/playbooks',     label: 'Playbooks',      role: 'admin' },
  { to: '/maintenance',   label: 'Wartungsfenster', role: 'admin' },
  { to: '/scheduler',     label: 'Scheduler',      role: 'admin' },
  { to: '/cve',           label: 'CVE-Feed',        role: 'admin' },
  { to: '/notifications', label: 'Alerts',         role: 'admin' },
  { to: '/settings',      label: 'Settings',       role: 'admin' },
  { to: '/users',         label: 'Benutzer',       role: 'admin' },
  { to: '/auditlog',      label: 'Audit-Log',      role: 'admin' },
]

const visibleLinks = computed(() =>
  allLinks.filter(l => !l.role || auth.isAdmin)
)

const roleBadge = computed(() => ({
  admin:  'bg-white/20 text-white',
  user:   'bg-white/15 text-white/80',
  viewer: 'bg-white/10 text-white/60',
}[auth.user?.role] ?? 'bg-white/10 text-white/60'))

function logout() {
  auth.logout()
  router.push('/login')
}
</script>
