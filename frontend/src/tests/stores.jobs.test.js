import { describe, it, expect, beforeEach, vi } from 'vitest'
import { setActivePinia, createPinia } from 'pinia'

vi.mock('../api/index.js', () => ({
  jobsApi: {
    list: vi.fn().mockResolvedValue({ data: [] }),
    create: vi.fn(),
    remove: vi.fn(),
  },
}))

import { useJobsStore } from '../stores/jobs.js'

describe('useJobsStore', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
  })

  it('starts with empty jobs and not loading', () => {
    const store = useJobsStore()
    expect(store.jobs).toEqual([])
    expect(store.loading).toBe(false)
  })

  it('watchJob sets activeLog jobId and resets lines', () => {
    const store = useJobsStore()
    store.watchJob(42)
    expect(store.activeLog.jobId).toBe(42)
    expect(store.activeLog.lines).toEqual([])
  })

  it('handleJobUpdate updates status of existing job', () => {
    const store = useJobsStore()
    store.jobs = [{ id: 1, status: 'pending' }]
    store.handleJobUpdate({ job_id: 1, status: 'running' })
    expect(store.jobs[0].status).toBe('running')
  })

  it('handleJobLog appends line to activeLog when jobId matches', () => {
    const store = useJobsStore()
    store.watchJob(7)
    store.handleJobLog({ job_id: 7, line: 'hello' })
    expect(store.activeLog.lines).toContain('hello')
  })
})
