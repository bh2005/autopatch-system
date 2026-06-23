<template>
  <aside
    class="flex flex-col bg-ks-700 dark:bg-slate-900 h-screen flex-shrink-0 transition-all duration-200 overflow-hidden z-40"
    :class="sidebar.collapsed ? 'w-14' : 'w-56'"
  >
    <!-- Header -->
    <div class="flex items-center gap-2 h-14 px-2 border-b border-white/10 flex-shrink-0">
      <button
        @click="sidebar.toggle()"
        class="p-1.5 rounded text-white/60 hover:text-white hover:bg-white/10 transition-colors flex-shrink-0"
        :title="sidebar.collapsed ? 'Aufklappen' : 'Einklappen'"
      >
        <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 6h16M4 12h16M4 18h16"/>
        </svg>
      </button>
      <a v-show="!sidebar.collapsed" href="/" class="flex items-center gap-2 overflow-hidden min-w-0">
        <img src="/images/ap_logo.svg" alt="AutoPatch" class="h-7 w-auto rounded flex-shrink-0" />
        <div class="leading-tight min-w-0">
          <div class="text-white font-bold text-sm tracking-wide whitespace-nowrap">AutoPatch</div>
          <div class="text-white/40 text-[9px] tracking-widest uppercase whitespace-nowrap">Manager</div>
        </div>
      </a>
    </div>

    <!-- Nav -->
    <nav class="flex-1 overflow-y-auto overflow-x-hidden py-2 space-y-0.5 px-1.5">
      <template v-for="link in mainLinks" :key="link.to">
        <NavLink :link="link" :collapsed="sidebar.collapsed" />
      </template>

      <div v-if="auth.isAdmin" class="my-2 mx-1 border-t border-white/10" />

      <template v-if="auth.isAdmin" v-for="link in adminLinks" :key="link.to">
        <NavLink :link="link" :collapsed="sidebar.collapsed" />
      </template>
    </nav>

    <!-- Bottom -->
    <div class="border-t border-white/10 px-2 py-2 flex-shrink-0 space-y-1.5">
      <!-- Icon buttons + WS dot -->
      <div class="flex items-center gap-0.5" :class="sidebar.collapsed ? 'flex-col' : ''">
        <button
          @click="$emit('openSearch')"
          class="p-1.5 rounded text-white/60 hover:text-white hover:bg-white/10 transition-colors"
          title="Suche (Ctrl+K)"
        >
          <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z"/>
          </svg>
        </button>
        <button
          @click="$emit('openHelp')"
          class="p-1.5 rounded text-white/60 hover:text-white hover:bg-white/10 transition-colors text-sm font-bold w-7 h-7 flex items-center justify-center"
          title="Hilfe (F1)"
        >?</button>
        <button
          @click="theme.toggle()"
          class="p-1.5 rounded text-white/60 hover:text-white hover:bg-white/10 transition-colors"
          :title="theme.isDark ? 'Light Mode' : 'Dark Mode'"
        >
          <svg class="w-4 h-4" fill="currentColor" viewBox="0 0 20 20">
            <path v-if="theme.isDark" fill-rule="evenodd" clip-rule="evenodd" d="M10 2a1 1 0 011 1v1a1 1 0 11-2 0V3a1 1 0 011-1zm4 8a4 4 0 11-8 0 4 4 0 018 0zm-.464 4.95l.707.707a1 1 0 001.414-1.414l-.707-.707a1 1 0 00-1.414 1.414zm2.12-10.607a1 1 0 010 1.414l-.706.707a1 1 0 11-1.414-1.414l.707-.707a1 1 0 011.414 0zM17 11a1 1 0 100-2h-1a1 1 0 100 2h1zm-7 4a1 1 0 011 1v1a1 1 0 11-2 0v-1a1 1 0 011-1zM5.05 6.464A1 1 0 106.465 5.05l-.708-.707a1 1 0 00-1.414 1.414l.707.707zm1.414 8.486l-.707.707a1 1 0 01-1.414-1.414l.707-.707a1 1 0 011.414 1.414zM4 11a1 1 0 100-2H3a1 1 0 000 2h1z"/>
            <path v-else d="M17.293 13.293A8 8 0 016.707 2.707a8.001 8.001 0 1010.586 10.586z"/>
          </svg>
        </button>
        <span
          class="w-2 h-2 rounded-full flex-shrink-0 transition-colors"
          :class="[ws.connected ? 'bg-green-400' : 'bg-red-400', sidebar.collapsed ? 'mt-1' : 'ml-auto']"
          :title="ws.connected ? 'WebSocket verbunden' : 'WebSocket getrennt'"
        />
      </div>

      <!-- User row (expanded only) -->
      <div v-if="!sidebar.collapsed" class="flex items-center gap-2 px-1">
        <div class="flex-1 min-w-0">
          <div class="text-white text-xs font-medium truncate">{{ auth.user?.username }}</div>
          <div class="text-white/40 text-[10px] uppercase tracking-wide">{{ auth.user?.role }}</div>
        </div>
        <button
          @click="logout"
          class="p-1.5 rounded text-white/50 hover:text-white hover:bg-white/10 transition-colors flex-shrink-0"
          title="Abmelden"
        >
          <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
              d="M17 16l4-4m0 0l-4-4m4 4H7m6 4v1a3 3 0 01-3 3H6a3 3 0 01-3-3V7a3 3 0 013-3h4a3 3 0 013 3v1"/>
          </svg>
        </button>
      </div>
      <!-- Logout icon only (collapsed) -->
      <div v-else class="flex justify-center">
        <button
          @click="logout"
          class="p-1.5 rounded text-white/50 hover:text-white hover:bg-white/10 transition-colors"
          title="Abmelden"
        >
          <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
              d="M17 16l4-4m0 0l-4-4m4 4H7m6 4v1a3 3 0 01-3 3H6a3 3 0 01-3-3V7a3 3 0 013-3h4a3 3 0 013 3v1"/>
          </svg>
        </button>
      </div>
    </div>
  </aside>
</template>

<script setup>
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore }    from '../stores/auth.js'
import { useThemeStore }   from '../stores/theme.js'
import { useWsStore }      from '../stores/ws.js'
import { useSidebarStore } from '../stores/sidebar.js'
import NavLink             from './SidebarNavLink.vue'

defineEmits(['openSearch', 'openHelp'])

const auth    = useAuthStore()
const theme   = useThemeStore()
const ws      = useWsStore()
const sidebar = useSidebarStore()
const router  = useRouter()

const IC = {
  home:      'M3 12l2-2m0 0l7-7 7 7M5 10v10a1 1 0 001 1h3m10-11l2 2m-2-2v10a1 1 0 01-1 1h-3m-6 0a1 1 0 001-1v-4a1 1 0 011-1h2a1 1 0 011 1v4a1 1 0 001 1m-6 0h6',
  server:    'M5 12h14M5 12a2 2 0 01-2-2V6a2 2 0 012-2h14a2 2 0 012 2v4a2 2 0 01-2 2M5 12a2 2 0 00-2 2v4a2 2 0 002 2h14a2 2 0 002-2v-4a2 2 0 00-2-2m-2-4h.01M17 16h.01',
  jobs:      'M14.752 11.168l-3.197-2.132A1 1 0 0010 9.87v4.263a1 1 0 001.555.832l3.197-2.132a1 1 0 000-1.664zM21 12a9 9 0 11-18 0 9 9 0 0118 0z',
  chart:     'M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z',
  book:      'M12 6.253v13m0-13C10.832 5.477 9.246 5 7.5 5S4.168 5.477 3 6.253v13C4.168 18.477 5.754 18 7.5 18s3.332.477 4.5 1.253m0-13C13.168 5.477 14.754 5 16.5 5c1.747 0 3.332.477 4.5 1.253v13C19.832 18.477 18.247 18 16.5 18c-1.746 0-3.332.477-4.5 1.253',
  clock:     'M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z',
  calendar:  'M8 7V3m8 4V3m-9 8h10M5 21h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v12a2 2 0 002 2z',
  shield:    'M9 12l2 2 4-4m5.618-4.016A11.955 11.955 0 0112 2.944a11.955 11.955 0 01-8.618 3.04A12.02 12.02 0 003 9c0 5.591 3.824 10.29 9 11.622 5.176-1.332 9-6.03 9-11.622 0-1.042-.133-2.052-.382-3.016z',
  bell:      'M15 17h5l-1.405-1.405A2.032 2.032 0 0118 14.158V11a6.002 6.002 0 00-4-5.659V5a2 2 0 10-4 0v.341C7.67 6.165 6 8.388 6 11v3.159c0 .538-.214 1.055-.595 1.436L4 17h5m6 0v1a3 3 0 11-6 0v-1m6 0H9',
  cog:       'M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.065 2.572c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.572 1.065c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.065-2.572c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065zM15 12a3 3 0 11-6 0 3 3 0 016 0z',
  users:     'M12 4.354a4 4 0 110 5.292M15 21H3v-1a6 6 0 0112 0v1zm0 0h6v-1a6 6 0 00-9-5.197M13 7a4 4 0 11-8 0 4 4 0 018 0z',
  clipboard: 'M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2m-6 8h6m-6 4h6',
  terminal:  'M8 9l3 3-3 3m5 0h3M5 20h14a2 2 0 002-2V6a2 2 0 00-2-2H5a2 2 0 00-2 2v12a2 2 0 002 2z',
  package:   'M20 7l-8-4-8 4m16 0l-8 4m8-4v10l-8 4m0-10L4 7m8 4v10M4 7v10l8 4',
  manual:    'M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z',
  hardening: 'M12 15v2m-6 4h12a2 2 0 002-2v-6a2 2 0 00-2-2H6a2 2 0 00-2 2v6a2 2 0 002 2zm10-10V7a4 4 0 00-8 0v4h8z',
}

const mainLinks = [
  { to: '/',         label: 'Dashboard',      icon: IC.home,    exact: true },
  { to: '/hosts',    label: 'Hosts',          icon: IC.server,  exact: false },
  { to: '/jobs',     label: 'Jobs',           icon: IC.jobs,    exact: false },
  { to: '/reports',  label: 'Reports',        icon: IC.chart,   exact: false },
  { to: '/packages', label: 'Paket-Inventar', icon: IC.package,   exact: false },
  { to: '/lynis',    label: 'Lynis Audit',    icon: IC.hardening, exact: false },
]

const adminLinks = [
  { to: '/playbooks',     label: 'Playbooks',      icon: IC.book,      exact: false },
  { to: '/maintenance',   label: 'Wartung',        icon: IC.clock,     exact: false },
  { to: '/scheduler',     label: 'Scheduler',      icon: IC.calendar,  exact: false },
  { to: '/cve',           label: 'CVE-Feed',       icon: IC.shield,    exact: false },
  { to: '/notifications', label: 'Alerts',         icon: IC.bell,      exact: false },
  { to: '/settings',      label: 'Einstellungen',  icon: IC.cog,       exact: false },
  { to: '/users',         label: 'Benutzer',       icon: IC.users,     exact: false },
  { to: '/auditlog',      label: 'Audit-Log',      icon: IC.clipboard, exact: false },
  { to: '/syslogs',   label: 'System-Logs',  icon: IC.terminal, exact: false },
  { to: '/manuals',  label: 'Handbücher',   icon: IC.manual,   exact: false },
]

function logout() {
  auth.logout()
  router.push('/login')
}
</script>
