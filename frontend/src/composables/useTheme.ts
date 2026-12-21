import {computed, onMounted, ref, watch} from 'vue'

export type ThemeMode = 'dark-console' | 'light-tech'

const STORAGE_KEY = 'benchmark-theme'
const theme = ref<ThemeMode>('dark-console')

export function useTheme() {
  const isDark = computed(() => theme.value === 'dark-console')

  function applyTheme(value: ThemeMode) {
    theme.value = value
    document.documentElement.setAttribute('data-theme', value)
    localStorage.setItem(STORAGE_KEY, value)
  }

  function toggleTheme() {
    applyTheme(theme.value === 'dark-console' ? 'light-tech' : 'dark-console')
  }

  onMounted(() => {
    const saved = localStorage.getItem(STORAGE_KEY) as ThemeMode | null
    applyTheme(saved ?? 'dark-console')
  })

  watch(theme, value => {
    document.documentElement.setAttribute('data-theme', value)
  })

  return {
    theme,
    isDark,
    applyTheme,
    toggleTheme
  }
}
