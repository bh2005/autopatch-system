import { defineStore } from 'pinia'
import { ref } from 'vue'

export const useSidebarStore = defineStore('sidebar', () => {
  const collapsed = ref(localStorage.getItem('sb_collapsed') === '1')

  function toggle() {
    collapsed.value = !collapsed.value
    localStorage.setItem('sb_collapsed', collapsed.value ? '1' : '0')
  }

  return { collapsed, toggle }
})
