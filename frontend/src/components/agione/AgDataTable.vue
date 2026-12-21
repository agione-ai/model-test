<script setup lang="ts">
export interface AgDataTableColumn {
  key: string
  label: string
  mono?: boolean
}

withDefaults(defineProps<{
  columns: AgDataTableColumn[]
  rows: Record<string, unknown>[]
  emptyText?: string
}>(), {
  emptyText: '暂无数据 / No data'
})
</script>

<template>
  <table class="ag-data-table">
    <thead>
      <tr>
        <th v-for="column in columns" :key="column.key">{{ column.label }}</th>
      </tr>
    </thead>
    <tbody>
      <tr v-if="rows.length === 0">
        <td :colspan="columns.length">{{ emptyText }}</td>
      </tr>
      <tr v-for="(row, index) in rows" :key="index">
        <td v-for="column in columns" :key="column.key" :class="{ 'mono-cell': column.mono }">
          <slot :name="column.key" :row="row" :value="row[column.key]">
            {{ row[column.key] }}
          </slot>
        </td>
      </tr>
    </tbody>
  </table>
</template>
