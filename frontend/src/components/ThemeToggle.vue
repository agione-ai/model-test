<script setup lang="ts">
import type {ThemeMode} from '../composables/useTheme'

defineProps<{
  modelValue: ThemeMode
}>()

const emit = defineEmits<{
  'update:modelValue': [ThemeMode]
}>()
</script>

<template>
  <div class="theme-toggle">
    <button
      type="button"
      class="theme-toggle__button"
      :class="{ active: modelValue === 'dark-console' }"
      @click="emit('update:modelValue', 'dark-console')"
    >
      Dark
    </button>
    <button
      type="button"
      class="theme-toggle__button"
      :class="{ active: modelValue === 'light-tech' }"
      @click="emit('update:modelValue', 'light-tech')"
    >
      Light
    </button>
  </div>
</template>
