<template>
  <Teleport to="body">
    <div
      v-if="show"
      class="fixed inset-0 bg-gray-900/90 flex items-center justify-center z-[60] p-4"
      @keydown.esc.stop="$emit('close')"
    >
      <div
        class="bg-gray-950 rounded-2xl shadow-2xl ring-1 ring-gray-700 flex flex-col w-full max-w-6xl"
        style="height: 82vh"
      >
        <!-- ── Titelleiste ─────────────────────────────────────── -->
        <div class="flex items-center justify-between px-4 py-2.5 border-b border-gray-800 bg-gray-900 rounded-t-2xl flex-shrink-0">
          <!-- macOS-style traffic lights + connection indicator -->
          <div class="flex items-center gap-3">
            <div class="flex gap-1.5">
              <span class="w-3 h-3 rounded-full bg-red-500 cursor-pointer" @click="$emit('close')" title="Schließen"></span>
              <span class="w-3 h-3 rounded-full bg-yellow-400"></span>
              <span
                class="w-3 h-3 rounded-full transition-colors"
                :class="connected ? 'bg-green-500' : 'bg-gray-600 animate-pulse'"
                :title="connected ? 'Verbunden' : 'Verbinde…'"
              ></span>
            </div>
            <span class="font-mono text-sm text-gray-300 select-none">
              {{ host?.ssh_user }}@{{ host?.hostname }}
            </span>
            <span class="text-xs text-gray-600 hidden sm:inline">{{ host?.ip }}:{{ host?.ssh_port }}</span>
          </div>

          <!-- Aktionsleiste rechts -->
          <div class="flex items-center gap-2">
            <span v-if="!connected && !error" class="text-xs text-gray-500 animate-pulse">Verbinde…</span>
            <span v-if="error" class="text-xs text-red-400">{{ error }}</span>
            <button
              class="text-gray-500 hover:text-gray-200 transition-colors p-1 rounded hover:bg-gray-800"
              title="Terminal schließen (Esc)"
              @click="$emit('close')"
            >
              <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"/>
              </svg>
            </button>
          </div>
        </div>

        <!-- ── xterm.js Container ──────────────────────────────── -->
        <div ref="termRef" class="flex-1 min-h-0 overflow-hidden p-1 bg-[#030712] rounded-b-2xl" />
      </div>
    </div>
  </Teleport>
</template>

<script setup>
import { ref, watch, nextTick, onUnmounted } from 'vue'
import { useAuthStore } from '../stores/auth.js'

const props = defineProps({
  show: { type: Boolean, default: false },
  host: { type: Object, default: null },
})
const emit = defineEmits(['close'])

const auth      = useAuthStore()
const termRef   = ref(null)
const connected = ref(false)
const error     = ref('')

let term     = null
let fitAddon = null
let ws       = null
let observer = null

// ── Watch show prop ────────────────────────────────────────────────────────────
watch(
  () => props.show,
  async (val) => {
    if (val && props.host) {
      error.value = ''
      await nextTick()
      await openTerminal()
    } else {
      closeTerminal()
    }
  },
)

// ── Terminal öffnen ────────────────────────────────────────────────────────────
async function openTerminal() {
  // xterm.js dynamisch laden (Tree-Shaking, nur bei Bedarf)
  const [{ Terminal }, { FitAddon }] = await Promise.all([
    import('@xterm/xterm'),
    import('@xterm/addon-fit'),
  ])
  await import('@xterm/xterm/css/xterm.css')

  term = new Terminal({
    cursorBlink:   true,
    cursorStyle:   'block',
    fontFamily:    '"Cascadia Code", "Fira Code", "JetBrains Mono", Menlo, Monaco, monospace',
    fontSize:      13,
    lineHeight:    1.2,
    scrollback:    5000,
    theme: {
      background:           '#030712',
      foreground:           '#f3f4f6',
      cursor:               '#6ee7b7',
      cursorAccent:         '#030712',
      selectionBackground:  '#173b7a66',
      black:   '#1f2937', red:     '#f87171',
      green:   '#86efac', yellow:  '#fde68a',
      blue:    '#93c5fd', magenta: '#c4b5fd',
      cyan:    '#67e8f9', white:   '#e5e7eb',
      brightBlack:    '#374151', brightRed:    '#fca5a5',
      brightGreen:    '#a7f3d0', brightYellow: '#fef08a',
      brightBlue:     '#bfdbfe', brightMagenta:'#ddd6fe',
      brightCyan:     '#a5f3fc', brightWhite:  '#f9fafb',
    },
  })

  fitAddon = new FitAddon()
  term.loadAddon(fitAddon)
  term.open(termRef.value)

  await nextTick()
  fitAddon.fit()

  // ── WebSocket zur Backend-Route /ws/terminal/{id}?token=... ────────────────
  const proto = location.protocol === 'https:' ? 'wss' : 'ws'
  const wsUrl = `${proto}://${location.host}/ws/terminal/${props.host.id}?token=${auth.token}`
  ws = new WebSocket(wsUrl)
  ws.binaryType = 'arraybuffer'

  ws.onopen = () => {
    connected.value = true
    term.focus()
  }

  ws.onclose = (ev) => {
    connected.value = false
    if (ev.code === 4003) error.value = 'Kein Zugriff (nur Admins)'
    else if (ev.code === 4001) error.value = 'Nicht authentifiziert'
    else if (ev.code !== 1000) error.value = 'Verbindung getrennt'
  }

  ws.onerror = () => {
    connected.value = false
    error.value = 'WebSocket-Fehler'
  }

  ws.onmessage = (e) => {
    if (e.data instanceof ArrayBuffer) {
      term.write(new Uint8Array(e.data))
    } else {
      term.write(e.data)
    }
  }

  // Tastatureingabe → SSH
  term.onData((data) => {
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(new TextEncoder().encode(data))
    }
  })

  // Fenstergröße → Backend (PTY resize)
  term.onResize(({ cols, rows }) => {
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify({ type: 'resize', cols, rows }))
    }
  })

  // Automatisches Resize wenn Container sich ändert
  observer = new ResizeObserver(() => fitAddon?.fit())
  if (termRef.value) observer.observe(termRef.value)
}

// ── Terminal schließen ─────────────────────────────────────────────────────────
function closeTerminal() {
  observer?.disconnect()
  observer  = null
  ws?.close()
  ws        = null
  term?.dispose()
  term      = null
  fitAddon  = null
  connected.value = false
  error.value     = ''
}

onUnmounted(closeTerminal)
</script>
