import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '../stores/auth.js'
import DashboardView     from '../views/DashboardView.vue'
import HostsView         from '../views/HostsView.vue'
import JobsView          from '../views/JobsView.vue'
import ReportsView       from '../views/ReportsView.vue'
import SettingsView      from '../views/SettingsView.vue'
import UsersView         from '../views/UsersView.vue'
import SchedulerView     from '../views/SchedulerView.vue'
import NotificationsView from '../views/NotificationsView.vue'
import AuditLogView      from '../views/AuditLogView.vue'
import LoginView         from '../views/LoginView.vue'
import PlaybooksView     from '../views/PlaybooksView.vue'
import RolloutsView     from '../views/RolloutsView.vue'
import MaintenanceView   from '../views/MaintenanceView.vue'
import CVEView           from '../views/CVEView.vue'
import SystemLogsView   from '../views/SystemLogsView.vue'
import ManualsView      from '../views/ManualsView.vue'
import PackagesView     from '../views/PackagesView.vue'
import LynisView        from '../views/LynisView.vue'

const routes = [
  { path: '/login',         component: LoginView,         meta: { public: true } },
  { path: '/',              component: DashboardView,     meta: { title: 'Dashboard' } },
  { path: '/hosts',         component: HostsView,         meta: { title: 'Hosts' } },
  { path: '/jobs',          component: JobsView,          meta: { title: 'Jobs' } },
  { path: '/reports',       component: ReportsView,       meta: { title: 'Reports' } },
  { path: '/packages',      component: PackagesView,      meta: { title: 'Paket-Inventar' } },
  { path: '/lynis',         component: LynisView,         meta: { title: 'Lynis Audit' } },
  { path: '/manuals',       component: ManualsView,       meta: { title: 'Handbücher', role: 'admin' } },
  { path: '/playbooks',     component: PlaybooksView,     meta: { title: 'Playbooks',    role: 'admin' } },
  { path: '/rollouts',     component: RolloutsView,      meta: { title: 'Rollouts',     role: 'admin' } },
  { path: '/maintenance',   component: MaintenanceView,   meta: { title: 'Wartungsfenster', role: 'admin' } },
  { path: '/cve',           component: CVEView,           meta: { title: 'CVE-Feed',        role: 'admin' } },
  { path: '/scheduler',     component: SchedulerView,     meta: { title: 'Scheduler',    role: 'admin' } },
  { path: '/notifications', component: NotificationsView, meta: { title: 'Alerts',       role: 'admin' } },
  { path: '/settings',      component: SettingsView,      meta: { title: 'Settings',     role: 'admin' } },
  { path: '/users',         component: UsersView,         meta: { title: 'Benutzer',     role: 'admin' } },
  { path: '/auditlog',      component: AuditLogView,      meta: { title: 'Audit-Log',    role: 'admin' } },
  { path: '/syslogs',      component: SystemLogsView,    meta: { title: 'System-Logs',  role: 'admin' } },
]

const router = createRouter({ history: createWebHistory(), routes })

router.beforeEach(async (to) => {
  const auth = useAuthStore()
  if (to.meta.public) return true
  if (!auth.isLoggedIn) return '/login'
  if (!auth.user) {
    try { await auth.fetchMe() }
    catch (e) {
      if (e.response?.status === 401) { auth.logout(); return '/login' }
    }
  }
  if (to.meta.role === 'admin' && !auth.isAdmin) return '/'
  return true
})

export default router
