import axios from 'axios'

const TOKEN_KEY = 'autopatch_token'

const api = axios.create({ baseURL: '/api' })

// Inject stored token into every request
api.interceptors.request.use(config => {
  const token = localStorage.getItem(TOKEN_KEY)
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

// On 401: clear session and redirect to login
api.interceptors.response.use(
  res => res,
  err => {
    if (err.response?.status === 401) {
      localStorage.removeItem(TOKEN_KEY)
      if (window.location.pathname !== '/login') {
        window.location.href = '/login'
      }
    }
    return Promise.reject(err)
  }
)

export const hostsApi = {
  list:         () => api.get('/hosts'),
  get:          (id) => api.get(`/hosts/${id}`),
  create:       (data) => api.post('/hosts', data),
  update:       (id, data) => api.put(`/hosts/${id}`, data),
  remove:       (id) => api.delete(`/hosts/${id}`),
  listGroups:   () => api.get('/hosts/groups/list'),
}

export const jobsApi = {
  list:    () => api.get('/jobs'),
  get:     (id) => api.get(`/jobs/${id}`),
  create:  (data) => api.post('/jobs', data),
  update:  (id, data) => api.put(`/jobs/${id}`, data),
  remove:  (id, force = false) => api.delete(`/jobs/${id}`, force ? { params: { force: true } } : {}),
  cancel:  (id) => api.post(`/jobs/${id}/cancel`),
  dryrun:  (data) => api.post('/jobs/dryrun', data),
}

export const reportsApi = {
  summary: () => api.get('/reports/summary'),
  history: (limit = 50) => api.get(`/reports/history?limit=${limit}`),
  host:    (id) => api.get(`/reports/host/${id}`),
}

export const settingsApi = {
  getAll:     () => api.get('/settings'),
  update:     (key, value) => api.put(`/settings/${key}`, { value }),
  testProxy:  () => api.post('/settings/proxy/test'),
}

export const schedulerApi = {
  list:    () => api.get('/scheduler'),
  create:  (data) => api.post('/scheduler', data),
  update:  (id, data) => api.put(`/scheduler/${id}`, data),
  remove:  (id) => api.delete(`/scheduler/${id}`),
  runNow:  (id) => api.post(`/scheduler/${id}/run`),
}

export const notificationsApi = {
  list:   () => api.get('/notifications'),
  create: (data) => api.post('/notifications', data),
  update: (id, data) => api.put(`/notifications/${id}`, data),
  remove: (id) => api.delete(`/notifications/${id}`),
  test:   (id) => api.post(`/notifications/test/${id}`),
}

export const playbooksApi = {
  list:   () => api.get('/playbooks'),
  get:    (id) => api.get(`/playbooks/${id}`),
  create: (data) => api.post('/playbooks', data),
  update: (id, data) => api.put(`/playbooks/${id}`, data),
  remove: (id) => api.delete(`/playbooks/${id}`),
  run:    (id, data) => api.post(`/playbooks/${id}/run`, data),
  lint:   (id) => api.post(`/playbooks/${id}/lint`),
}

export const maintenanceApi = {
  list:   () => api.get('/maintenance'),
  create: (data) => api.post('/maintenance', data),
  update: (id, data) => api.put(`/maintenance/${id}`, data),
  remove: (id) => api.delete(`/maintenance/${id}`),
}

export const usersApi = {
  list:       () => api.get('/users'),
  create:     (data) => api.post('/users', data),
  update:     (id, data) => api.put(`/users/${id}`, data),
  remove:     (id) => api.delete(`/users/${id}`),
  setHosts:   (id, host_ids) => api.put(`/users/${id}/hosts`, { host_ids }),
}

export const auditLogApi = {
  list:    (params) => api.get('/auditlog', { params }),
  actions: ()       => api.get('/auditlog/actions'),
}

export const inventorySyncApi = {
  preview: ()           => api.get('/inventory-sync/preview'),
  sync:    (mode)       => api.post('/inventory-sync', { mode }),
}

export const factsApi = {
  collect: (host_id) => api.post(`/facts/${host_id}`),
}

export const searchApi = {
  query: (q) => api.get('/search', { params: { q } }),
}

export const cveApi = {
  check:      (host_id) => api.post(`/cve/check/${host_id}`),
  trivy:      (host_id) => api.post(`/cve/trivy/${host_id}`),
  getCheck:   (host_id) => api.get(`/cve/check/${host_id}`),
  getHistory: (host_id) => api.get(`/cve/history/${host_id}`),
  summary:    () => api.get('/cve/summary'),
}

export const complianceApi = {
  summary:      () => api.get('/compliance/summary'),
  hostDiffs:    (host_id) => api.get(`/compliance/host/${host_id}/diff`),
  hostPackages: (host_id) => api.get(`/compliance/host/${host_id}/packages`),
}

export const rolloutsApi = {
  list:    () => api.get('/rollouts'),
  get:     (id) => api.get(`/rollouts/${id}`),
  create:  (data) => api.post('/rollouts', data),
  start:   (id) => api.post(`/rollouts/${id}/start`),
  approve: (id) => api.post(`/rollouts/${id}/approve`),
  cancel:  (id) => api.post(`/rollouts/${id}/cancel`),
  remove:  (id) => api.delete(`/rollouts/${id}`),
}

export const syslogsApi = {
  list: (level = 'ALL', limit = 500) => api.get('/syslogs', { params: { level, limit } }),
}

export const ansibleFilesApi = {
  list:    () => api.get('/ansible-files'),
  read:    (path) => api.get('/ansible-files/content', { params: { path } }),
  write:   (path, content) => api.put('/ansible-files/content', { content }, { params: { path } }),
}

export const manualsApi = {
  list:    () => api.get('/manuals'),
  content: (name) => api.get(`/manuals/${encodeURIComponent(name)}/content`),
  upload:  (file) => {
    const fd = new FormData()
    fd.append('file', file)
    return api.post('/manuals', fd, { headers: { 'Content-Type': 'multipart/form-data' } })
  },
  remove: (name) => api.delete(`/manuals/${encodeURIComponent(name)}`),
}

export const sshkeysApi = {
  info:    () => api.get('/sshkeys/info'),
  upload:  (file) => {
    const fd = new FormData()
    fd.append('file', file)
    return api.post('/sshkeys/upload', fd, { headers: { 'Content-Type': 'multipart/form-data' } })
  },
  remove:            () => api.delete('/sshkeys'),
  test:              (host_ids) => api.post('/sshkeys/test', { host_ids }),
  generate:          (keyType = 'ed25519', comment = 'autopatch@example.com') =>
    api.post('/sshkeys/generate', { key_type: keyType, comment }),
  deployKey: (host_id, temp_user, temp_password) =>
    api.post('/sshkeys/deploy', { host_id, temp_user, temp_password }),
  downloadPublicKey: async () => {
    const { data } = await api.get('/sshkeys/public-key', { responseType: 'blob' })
    const url = URL.createObjectURL(data)
    const a = document.createElement('a')
    a.href = url
    a.download = 'autopatch_id.pub'
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(url)
  },
}

export const lynisApi = {
  summary:     () => api.get('/lynis/summary'),
  hostHistory: (id) => api.get(`/lynis/host/${id}`),
}
