<script setup lang="ts">
import {useRoute, useRouter} from 'vue-router'
import {sidebarNavigationItems} from '../app/navigation'

const route = useRoute()
const router = useRouter()

const captions: Record<string, string> = {
  dashboard: '概览',
  compare: 'Workbench',
  inspection: 'Health Check',
  models: 'Registry',
  mockers: 'Mock API',
  monitoring: 'Observability',
  docs: 'Integration',
  history: 'Archive'
}
</script>

<template>
  <aside class="app-sidebar">
    <div class="sidebar-shell">
      <div class="sidebar-brand">
        <span class="sidebar-brand__mark">MT</span>
        <p class="eyebrow">Model Tester</p>
        <h2>模型测试控制台</h2>
      </div>
    <nav class="sidebar-nav">
      <button
        v-for="menu in sidebarNavigationItems"
        :key="menu.name"
        class="sidebar-link"
        :class="{ active: route.name === menu.name }"
        @click="router.push({ name: menu.name })"
      >
        <span class="sidebar-link__text">
          <span class="sidebar-link__title">{{ menu.navLabel }}</span>
          <span class="sidebar-link__caption">{{ captions[menu.name] }}</span>
        </span>
      </button>
    </nav>
    </div>
  </aside>
</template>
