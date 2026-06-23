import { defineStore } from 'pinia'
import { ref } from 'vue'
import { jobsApi } from '../api/index.js'

export const useJobsStore = defineStore('jobs', () => {
  const jobs = ref([])
  const activeLog = ref({ jobId: null, lines: [] })
  const loading = ref(false)

  async function fetchAll() {
    loading.value = true
    try {
      const { data } = await jobsApi.list()
      jobs.value = data
    } finally {
      loading.value = false
    }
  }

  async function create(payload) {
    const { data } = await jobsApi.create(payload)
    await fetchAll()
    return data.id
  }

  function handleJobUpdate(msg) {
    const j = jobs.value.find(j => j.id === msg.job_id)
    if (j) j.status = msg.status
    else fetchAll()
  }

  function handleJobLog(msg) {
    if (activeLog.value.jobId === msg.job_id) {
      activeLog.value.lines.push(msg.line)
    }
  }

  function watchJob(jobId) {
    activeLog.value = { jobId, lines: [] }
  }

  return { jobs, activeLog, loading, fetchAll, create, handleJobUpdate, handleJobLog, watchJob }
})
