<script setup lang="ts">
import {computed} from 'vue'
import {useRoute} from 'vue-router'
import AppHeader from '../components/AppHeader.vue'
import AppSidebar from '../components/AppSidebar.vue'
import {type ThemeMode, useTheme} from '../composables/useTheme'

const route = useRoute()
const { theme, applyTheme } = useTheme()

const title = computed(() => String(route.meta.title ?? '模型性能测试'))

function updateTheme(value: ThemeMode) {
  applyTheme(value)
}
</script>

<template>
  <div class="app-shell">
    <AppSidebar />
    <div class="app-main">
      <AppHeader :title="title" :theme="theme" @update:theme="updateTheme" />
      <router-view />
    </div>
  </div>
</template>
