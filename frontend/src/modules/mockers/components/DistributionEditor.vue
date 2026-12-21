<script setup lang="ts">
import type {DistributionBucket, DistributionOutcome} from '../types'

const props = defineProps<{
  title: string
  unit: string
  buckets: DistributionBucket[]
}>()

const emit = defineEmits<{
  'update:buckets': [DistributionBucket[]]
}>()

function updateBucket(index: number, patch: Partial<DistributionBucket>) {
  const next = props.buckets.map((bucket, bucketIndex) => bucketIndex === index ? { ...bucket, ...patch } : bucket)
  emit('update:buckets', next)
}

function addBucket() {
  emit('update:buckets', [...props.buckets, { weight: 1, min: 0, max: 0, outcome: 'SUCCESS' }])
}

function removeBucket(index: number) {
  if (props.buckets.length <= 1) {
    return
  }
  emit('update:buckets', props.buckets.filter((_, bucketIndex) => bucketIndex !== index))
}
</script>

<template>
  <section class="mocker-distribution">
    <div class="mocker-distribution__header">
      <h3>{{ title }}</h3>
      <button class="compact" type="button" @click="addBucket">新增区间</button>
    </div>
    <table class="mocker-bucket-table">
      <thead>
        <tr>
          <th>权重</th>
          <th>最小{{ unit }}</th>
          <th>最大{{ unit }}</th>
          <th>结果</th>
          <th>操作</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="(bucket, index) in buckets" :key="index">
          <td><input :value="bucket.weight" type="number" min="1" @input="updateBucket(index, { weight: Number(($event.target as HTMLInputElement).value) })" /></td>
          <td><input :value="bucket.min" type="number" min="0" @input="updateBucket(index, { min: Number(($event.target as HTMLInputElement).value) })" /></td>
          <td><input :value="bucket.max" type="number" min="0" @input="updateBucket(index, { max: Number(($event.target as HTMLInputElement).value) })" /></td>
          <td>
            <select :value="bucket.outcome" @change="updateBucket(index, { outcome: ($event.target as HTMLSelectElement).value as DistributionOutcome })">
              <option value="SUCCESS">SUCCESS</option>
              <option value="ERROR">ERROR</option>
            </select>
          </td>
          <td><button class="text-action" type="button" @click="removeBucket(index)">删除</button></td>
        </tr>
      </tbody>
    </table>
  </section>
</template>
