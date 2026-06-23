import { defineStore } from 'pinia'
import { ref } from 'vue'

export const useWsStore = defineStore('ws', () => {
  const connected = ref(false)
  const listeners = new Map()
  let socket = null
  let retryTimer = null

  function on(type, cb) {
    if (!listeners.has(type)) listeners.set(type, new Set())
    listeners.get(type).add(cb)
    return () => listeners.get(type)?.delete(cb)
  }

  function connect() {
    const proto = location.protocol === 'https:' ? 'wss' : 'ws'
    socket = new WebSocket(`${proto}://${location.host}/ws`)

    socket.onopen = () => { connected.value = true }
    socket.onclose = () => {
      connected.value = false
      retryTimer = setTimeout(connect, 3000)
    }
    socket.onmessage = (ev) => {
      try {
        const msg = JSON.parse(ev.data)
        listeners.get(msg.type)?.forEach(cb => cb(msg))
        listeners.get('*')?.forEach(cb => cb(msg))
      } catch { /* ignore malformed */ }
    }
  }

  function disconnect() {
    clearTimeout(retryTimer)
    socket?.close()
  }

  return { connected, on, connect, disconnect }
})
