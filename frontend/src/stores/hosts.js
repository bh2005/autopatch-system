import { defineStore } from 'pinia'
import { ref } from 'vue'
import { hostsApi } from '../api/index.js'

export const useHostsStore = defineStore('hosts', () => {
  const hosts = ref([])
  const loading = ref(false)

  async function fetchAll() {
    loading.value = true
    try {
      const { data } = await hostsApi.list()
      hosts.value = data
    } finally {
      loading.value = false
    }
  }

  async function create(payload) {
    await hostsApi.create(payload)
    await fetchAll()
  }

  async function update(id, payload) {
    await hostsApi.update(id, payload)
    await fetchAll()
  }

  async function remove(id) {
    await hostsApi.remove(id)
    await fetchAll()
  }

  function applyStatusUpdate(hostname, status) {
    const h = hosts.value.find(h => h.hostname === hostname)
    if (h) h.status = status
  }

  return { hosts, loading, fetchAll, create, update, remove, applyStatusUpdate }
})
