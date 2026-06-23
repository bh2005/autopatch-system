<template>
  <div class="space-y-3">
    <!-- Job-Typ Toggle -->
    <div v-if="!noJobType">
      <label class="label">Job-Typ</label>
      <div class="flex rounded-lg border border-gray-200 dark:border-slate-600 overflow-hidden text-sm">
        <button
          type="button"
          class="flex-1 py-1.5 transition-colors"
          :class="modelValue.job_type !== 'cve_check' ? 'bg-ks-600 text-white font-medium' : 'text-gray-500 dark:text-slate-400 hover:bg-gray-50 dark:hover:bg-slate-700'"
          @click="emit('update:modelValue', {...modelValue, job_type: 'patch', playbook_id: null})"
        >Patching</button>
        <button
          type="button"
          class="flex-1 py-1.5 transition-colors border-l border-gray-200 dark:border-slate-600"
          :class="modelValue.job_type === 'cve_check' ? 'bg-ks-600 text-white font-medium' : 'text-gray-500 dark:text-slate-400 hover:bg-gray-50 dark:hover:bg-slate-700'"
          @click="emit('update:modelValue', {...modelValue, job_type: 'cve_check', playbook_id: null})"
        >CVE-Check</button>
      </div>
    </div>
    <div>
      <label class="label">Job-Name</label>
      <input :value="modelValue.name" @input="emit('update:modelValue', {...modelValue, name: $event.target.value})" class="input" :placeholder="modelValue.job_type === 'cve_check' ? 'CVE-Scan Alle Hosts' : 'Monatliches Patching'" />
    </div>
    <div>
      <label class="label">Ziel</label>
      <select :value="modelValue.target_type" @change="emit('update:modelValue', {...modelValue, target_type: $event.target.value, target_value: ''})" class="input">
        <option value="all">Alle Hosts</option>
        <option value="group">Gruppe</option>
        <option value="host">Einzelner Host (ID)</option>
      </select>
    </div>
    <div v-if="modelValue.target_type !== 'all'">
      <label class="label">{{ modelValue.target_type === 'group' ? 'Gruppe' : 'Host' }}</label>
      <select v-if="modelValue.target_type === 'group'"
        :value="modelValue.target_value"
        @change="emit('update:modelValue', {...modelValue, target_value: $event.target.value})"
        class="input"
      >
        <option value="">— Gruppe wählen —</option>
        <option v-for="g in groups" :key="g" :value="g">{{ g }}</option>
      </select>
      <select v-else-if="modelValue.target_type === 'host' && hosts.length"
        :value="modelValue.target_value"
        @change="emit('update:modelValue', {...modelValue, target_value: $event.target.value})"
        class="input"
      >
        <option value="">— Host wählen —</option>
        <option v-for="h in hosts" :key="h.id" :value="String(h.id)">{{ h.hostname }} ({{ h.ip_address }})</option>
      </select>
      <input v-else
        :value="modelValue.target_value"
        @input="emit('update:modelValue', {...modelValue, target_value: $event.target.value})"
        class="input"
        :placeholder="modelValue.target_type === 'group' ? 'Gruppenname' : 'Host-ID'"
      />
    </div>
    <div v-if="modelValue.job_type === 'cve_check'">
      <label class="label">Scan-Methode</label>
      <div class="flex rounded-lg border border-gray-200 dark:border-slate-600 overflow-hidden text-sm">
        <button
          type="button"
          class="flex-1 py-1.5 transition-colors"
          :class="modelValue.scan_method !== 'trivy' ? 'bg-ks-600 text-white font-medium' : 'text-gray-500 dark:text-slate-400 hover:bg-gray-50 dark:hover:bg-slate-700'"
          @click="emit('update:modelValue', {...modelValue, scan_method: 'osv'})"
        >OSV.dev</button>
        <button
          type="button"
          class="flex-1 py-1.5 transition-colors border-l border-gray-200 dark:border-slate-600"
          :class="modelValue.scan_method === 'trivy' ? 'bg-ks-600 text-white font-medium' : 'text-gray-500 dark:text-slate-400 hover:bg-gray-50 dark:hover:bg-slate-700'"
          @click="emit('update:modelValue', {...modelValue, scan_method: 'trivy'})"
        >Trivy</button>
      </div>
    </div>

    <div v-if="modelValue.job_type !== 'cve_check'">
      <label class="label">Playbook</label>
      <select
        :value="modelValue.playbook_id ?? ''"
        @change="emit('update:modelValue', {...modelValue, playbook_id: $event.target.value === '' ? null : +$event.target.value})"
        class="input"
      >
        <option value="">Standard-Patching (OS-basiert)</option>
        <option v-for="pb in playbooks" :key="pb.id" :value="pb.id">{{ pb.name }}</option>
      </select>
    </div>
  </div>
</template>

<script setup>
defineProps({
  modelValue: Object,
  groups:     { type: Array, default: () => [] },
  hosts:      { type: Array, default: () => [] },
  playbooks:  { type: Array, default: () => [] },
  noJobType:  { type: Boolean, default: false },
})
const emit = defineEmits(['update:modelValue'])
</script>
