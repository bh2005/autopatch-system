<template>
  <div class="card flex items-start justify-between gap-4 hover:shadow-md transition-shadow">
    <div class="flex-1 min-w-0">
      <div class="flex items-center gap-2 mb-1">
        <span class="font-semibold text-gray-800 truncate">{{ host.hostname }}</span>
        <span class="badge" :class="osBadge">{{ host.os_type }}</span>
      </div>
      <div class="text-xs text-gray-500">{{ host.ip }}</div>
      <div v-if="host.group_name" class="text-xs text-gray-400 mt-0.5">{{ host.group_name }}</div>
      <div v-if="host.last_seen" class="text-xs text-gray-400 mt-1">
        Last: {{ fmtDate(host.last_seen) }}
      </div>
    </div>
    <div class="flex flex-col items-end gap-2">
      <span class="badge" :class="statusBadge">{{ host.status }}</span>
      <div v-if="!readonly" class="flex gap-1 mt-1">
        <button @click="$emit('facts', host)"   class="btn-ghost text-xs py-1 px-2" title="System-Facts">📊</button>
        <button @click="$emit('cve', host)"     class="btn-ghost text-xs py-1 px-2" title="CVE-Check">🛡</button>
        <button @click="$emit('terminal', host)" class="btn-ghost text-xs py-1 px-2" title="Terminal öffnen">⌨</button>
        <button @click="$emit('edit', host)"    class="btn-ghost text-xs py-1 px-2">Edit</button>
        <button @click="$emit('remove', host)"  class="btn-danger text-xs py-1 px-2">Del</button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({ host: Object, readonly: { type: Boolean, default: false } })
defineEmits(['edit', 'remove', 'terminal', 'facts', 'cve'])

const osBadge = computed(() => ({
  debian: 'bg-blue-100 text-blue-700',
  ubuntu: 'bg-orange-100 text-orange-700',
  suse:   'bg-green-100 text-green-700',
}[props.host.os_type] ?? 'bg-gray-100 text-gray-600'))

const statusBadge = computed(() => ({
  ok:              'bg-green-100 text-green-700',
  updating:        'bg-blue-100 text-blue-700',
  error:           'bg-red-100 text-red-700',
  reboot_required: 'bg-yellow-100 text-yellow-700',
  unknown:         'bg-gray-100 text-gray-500',
}[props.host.status] ?? 'bg-gray-100 text-gray-500'))

function fmtDate(iso) {
  return new Date(iso).toLocaleString('de-DE')
}
</script>
