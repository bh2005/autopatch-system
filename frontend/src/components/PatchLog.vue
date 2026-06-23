<template>
  <div ref="box" class="bg-gray-900 rounded-lg p-3 h-72 overflow-y-auto font-mono text-xs text-green-400 leading-relaxed border border-gray-200">
    <div v-if="!lines.length" class="text-gray-600">Waiting for log output…</div>
    <div v-for="(line, i) in lines" :key="i" v-html="colorize(line)" />
  </div>
</template>

<script setup>
import { ref, watch, nextTick } from 'vue'

const props = defineProps({ lines: { type: Array, default: () => [] } })
const box = ref(null)

watch(() => props.lines.length, async () => {
  await nextTick()
  if (box.value) box.value.scrollTop = box.value.scrollHeight
})

function colorize(line) {
  const l = line.replace(/&/g,'&amp;').replace(/</g,'&lt;')
  if (/FAILED|ERROR|error/i.test(l))  return `<span class="text-red-400">${l}</span>`
  if (/ok=|changed=/i.test(l))        return `<span class="text-ks-300">${l}</span>`
  if (/PLAY|TASK/i.test(l))           return `<span class="text-yellow-400">${l}</span>`
  if (/skipping/i.test(l))            return `<span class="text-gray-500">${l}</span>`
  return l
}
</script>
