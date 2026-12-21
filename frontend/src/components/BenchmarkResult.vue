<script setup lang="ts">
import BenchmarkResultView from './result/BenchmarkResultView.vue'
import type {BenchmarkTaskResponse} from '../shared/types/task'

defineProps<{
  task: BenchmarkTaskResponse | null
}>()
</script>

<template>
  <BenchmarkResultView :task="task" />
</template>
