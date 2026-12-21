<script setup lang="ts">
import {computed, ref} from 'vue'
import AgCardBox from '../../../components/agione/AgCardBox.vue'
import AgDataTable from '../../../components/agione/AgDataTable.vue'
import AgHeaderBox from '../../../components/agione/AgHeaderBox.vue'
import AgStatusBadge from '../../../components/agione/AgStatusBadge.vue'
import DocsRecipeWorkbench from '../components/DocsRecipeWorkbench.vue'
import {mockerColumns, mockers, type BadgeStatus, type RecipeGroup} from '../data'

const selectedGroup = ref<RecipeGroup>('text')

const baseUrl = computed(() => {
  if (typeof window === 'undefined') return 'http://localhost:8081'
  return window.location.origin
})
const filteredMockers = computed(() => mockers.filter(item => item.group === selectedGroup.value))
const filteredMockerRows = computed<Record<string, unknown>[]>(() => filteredMockers.value.map(item => ({...item})))

function badgeStatusForValue(value: unknown): BadgeStatus {
  if (value === 'image') return 'info'
  if (value === 'video') return 'warning'
  if (value === 'audio') return 'recommended'
  return 'success'
}
</script>

<template>
  <section class="ag-main-box docs-page">
    <AgHeaderBox
      eyebrow="Integration Docs"
      title="接入文档"
      subtitle="基于 README 的模拟器协议、请求路径和示例 payload，面向调用方提供可直接对接的前端文档。"
    >
      <template #actions>
        <AgStatusBadge status="active" label="14 mockers" />
        <AgStatusBadge status="info" label="README aligned" />
      </template>
    </AgHeaderBox>

    <section class="docs-quick-grid">
      <article class="docs-endpoint-card">
        <p class="eyebrow">Current Endpoint</p>
        <h2>{{ baseUrl }}</h2>
        <p>页面会使用当前访问域名生成样例地址，部署到不同环境后无需改文档。</p>
      </article>
      <article class="docs-auth-card">
        <p class="eyebrow">Access Key Headers</p>
        <div class="docs-auth-list">
          <code>Authorization: Bearer your-access-key</code>
          <code>x-api-key: your-access-key</code>
          <code>api-key: your-access-key</code>
        </div>
      </article>
    </section>

    <DocsRecipeWorkbench
      v-model:selected-group="selectedGroup"
      :base-url="baseUrl"
    />

    <AgCardBox title="默认模拟器" eyebrow="Mocker Catalog">
      <AgDataTable :columns="mockerColumns" :rows="filteredMockerRows">
        <template #code="{ value }">
          <AgStatusBadge status="recommended" :label="String(value)" />
        </template>
        <template #protocol="{ row, value }">
          <AgStatusBadge :status="badgeStatusForValue(row.group)" :label="String(value)" />
        </template>
      </AgDataTable>
    </AgCardBox>
  </section>
</template>

<style scoped>
.docs-page {
  gap: var(--ui-space-lg);
}

.docs-quick-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.2fr) minmax(320px, 0.8fr);
  gap: var(--ui-space-base);
}

.docs-endpoint-card,
.docs-auth-card {
  padding: var(--ui-space-base);
  border: 1px solid var(--ui-border);
  border-radius: var(--ui-radius-lg);
  background: var(--ui-color-surface);
  box-shadow: var(--ui-shadow-sm);
}

.docs-endpoint-card {
  display: grid;
  gap: var(--ui-space-sm);
}

.docs-endpoint-card h2 {
  font-family: var(--ui-font-mono);
  font-size: 20px;
  overflow-wrap: anywhere;
}

.docs-endpoint-card p {
  color: var(--ui-text-muted);
  font-size: 13px;
}

.docs-auth-list {
  display: grid;
  gap: var(--ui-space-sm);
}

.docs-auth-list code {
  display: block;
  min-width: 0;
  padding: var(--ui-space-sm) var(--ui-space-md);
  border: 1px solid var(--ui-border);
  border-radius: var(--ui-radius-md);
  background: var(--ui-color-field);
  color: var(--ui-text-primary);
  font-family: var(--ui-font-mono);
  font-size: 12px;
  overflow-wrap: anywhere;
}

@media (max-width: 1180px) {
  .docs-quick-grid {
    grid-template-columns: 1fr;
  }
}
</style>
