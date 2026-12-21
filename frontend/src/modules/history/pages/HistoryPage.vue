<script setup lang="ts">
import {onMounted, ref} from 'vue'
import {useRouter} from 'vue-router'
import TaskDetailDrawer from '../../../components/TaskDetailDrawer.vue'
import TaskHistory from '../../../components/TaskHistory.vue'
import {useTaskHistory} from '../composables/useTaskHistory'
import {useTaskDetail} from '../../../shared/task/useTaskDetail'
import {useCompareTask} from '../../compare/composables/useCompareTask'

const historyStore = useTaskHistory()
const taskDetail = useTaskDetail()
const compareStore = useCompareTask()
const router = useRouter()
const drawerOpen = ref(false)

async function inspectTask(taskId: string) {
  drawerOpen.value = true
  await taskDetail.loadTask(taskId)
}

async function refillAndOpen(taskId: string) {
  await compareStore.refillTask(taskId)
  await router.push({ name: 'compare' })
}

onMounted(async () => {
  await historyStore.loadHistory()
})
</script>

<template>
  <section class="page-stack">
    <TaskHistory :history="historyStore.history.value" @select="inspectTask" @refill="refillAndOpen" />
    <TaskDetailDrawer :task="taskDetail.currentTask.value" :open="drawerOpen" :loading="taskDetail.loading.value" @close="drawerOpen = false" />
  </section>
</template>
