<template>
  <tr class="border-t border-gray-100 hover:bg-gray-50 cursor-pointer" @click="$emit('select', job)">
    <td class="py-2 px-3 text-sm text-gray-500">{{ job.id }}</td>
    <td class="py-2 px-3 text-sm font-medium text-gray-800">{{ job.name }}</td>
    <td class="py-2 px-3 text-sm text-gray-500">{{ job.target_type }} / {{ job.target_value ?? 'all' }}</td>
    <td class="py-2 px-3">
      <span class="badge" :class="statusClass">{{ job.status }}</span>
    </td>
    <td class="py-2 px-3 text-xs text-gray-400">{{ fmtDate(job.created_at) }}</td>
    <td class="py-2 px-3 text-xs text-gray-400">{{ job.finished_at ? fmtDate(job.finished_at) : '—' }}</td>
  </tr>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({ job: Object })
defineEmits(['select'])

const statusClass = computed(() => ({
  pending: 'bg-gray-100 text-gray-600',
  running: 'bg-blue-100 text-blue-700 animate-pulse',
  success: 'bg-green-100 text-green-700',
  failed:  'bg-red-100 text-red-700',
  partial: 'bg-yellow-100 text-yellow-700',
}[props.job.status] ?? 'bg-gray-100 text-gray-600'))

function fmtDate(iso) {
  return new Date(iso).toLocaleString('de-DE')
}
</script>
