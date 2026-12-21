<script setup lang="ts">
import {computed, ref} from 'vue'
import AgCardBox from '../../../components/agione/AgCardBox.vue'
import AgStatusBadge from '../../../components/agione/AgStatusBadge.vue'
import {mockers, recipes, recipeTabs, type BadgeStatus, type IntegrationRecipe, type RecipeGroup} from '../data'

const props = defineProps<{
  baseUrl: string
  selectedGroup: RecipeGroup
}>()

const emit = defineEmits<{
  'update:selectedGroup': [group: RecipeGroup]
}>()

const selectedRecipeKey = ref('openai-chat')
const copyStatus = ref('')
let copyStatusTimer: number | undefined

const filteredRecipes = computed(() => recipes.filter(item => item.group === props.selectedGroup))
const selectedRecipe = computed(() => recipes.find(item => item.key === selectedRecipeKey.value) ?? filteredRecipes.value[0])
const selectedEndpoint = computed(() => `${props.baseUrl}${selectedRecipe.value.path}`)
const selectedCurl = computed(() => curlFor(selectedRecipe.value))
const selectedBody = computed(() => selectedRecipe.value.body ? JSON.stringify(selectedRecipe.value.body, null, 2) : '')

function selectGroup(group: RecipeGroup) {
  emit('update:selectedGroup', group)
  selectedRecipeKey.value = recipes.find(item => item.group === group)?.key ?? selectedRecipeKey.value
  resetCopyStatus()
}

function selectRecipe(key: string) {
  selectedRecipeKey.value = key
  resetCopyStatus()
}

async function copyCurl() {
  resetCopyStatus()
  const copied = await copyText(selectedCurl.value)
  copyStatus.value = copied ? '已复制 / Copied' : '复制失败 / Copy failed'
  copyStatusTimer = window.setTimeout(() => {
    copyStatus.value = ''
    copyStatusTimer = undefined
  }, 2_000)
}

async function copyText(text: string) {
  if (await copyWithClipboardApi(text)) {
    return true
  }
  return copyWithTextarea(text)
}

async function copyWithClipboardApi(text: string) {
  if (!navigator.clipboard?.writeText) {
    return false
  }
  try {
    await navigator.clipboard.writeText(text)
    return true
  } catch {
    return false
  }
}

function copyWithTextarea(text: string) {
  const textarea = document.createElement('textarea')
  textarea.value = text
  textarea.setAttribute('readonly', 'true')
  textarea.style.position = 'fixed'
  textarea.style.inset = '0 auto auto -9999px'
  textarea.style.opacity = '0'
  document.body.appendChild(textarea)
  textarea.focus()
  textarea.select()
  try {
    return document.execCommand('copy')
  } catch {
    return false
  } finally {
    document.body.removeChild(textarea)
  }
}

function resetCopyStatus() {
  copyStatus.value = ''
  if (copyStatusTimer !== undefined) {
    window.clearTimeout(copyStatusTimer)
    copyStatusTimer = undefined
  }
}

function curlFor(recipe: IntegrationRecipe) {
  const endpoint = `${props.baseUrl}${recipe.path}`
  if (recipe.method === 'GET') {
    return `curl -s '${endpoint}'`
  }
  const headers = [
    "  -H 'Content-Type: application/json'",
    ...recipe.headers.map(header => `  -H '${header}'`)
  ]
  const payload = recipe.body ? [`  -d '${JSON.stringify(recipe.body, null, 2)}'`] : []
  return [
    `curl ${recipe.body?.stream ? '-N' : '-s'} -X ${recipe.method} '${endpoint}' \\`,
    ...headers.map(line => `${line} \\`),
    ...payload
  ].join('\n')
}

function badgeStatusFor(group: RecipeGroup): BadgeStatus {
  if (group === 'text') return 'success'
  if (group === 'image') return 'info'
  if (group === 'audio') return 'recommended'
  return 'warning'
}
</script>

<template>
  <section class="docs-workbench">
    <div class="docs-tabs" role="tablist" aria-label="protocol groups">
      <button
        v-for="tab in recipeTabs"
        :key="tab.key"
        type="button"
        class="docs-tab"
        :class="{ active: selectedGroup === tab.key }"
        @click="selectGroup(tab.key)"
      >
        <span>{{ tab.label }}</span>
        <small>{{ tab.caption }}</small>
        <AgStatusBadge :status="tab.status" :label="String(mockers.filter(item => item.group === tab.key).length)" />
      </button>
    </div>

    <div class="docs-recipe-layout">
      <aside class="docs-recipe-list">
        <button
          v-for="recipe in filteredRecipes"
          :key="recipe.key"
          type="button"
          class="docs-recipe-button"
          :class="{ active: selectedRecipeKey === recipe.key }"
          @click="selectRecipe(recipe.key)"
        >
          <span>{{ recipe.title }}</span>
          <small>{{ recipe.caption }}</small>
        </button>
      </aside>

      <article class="docs-recipe-detail">
        <div class="docs-recipe-detail__head">
          <div>
            <p class="eyebrow">{{ selectedRecipe.method }} Sample</p>
            <h2>{{ selectedRecipe.title }}</h2>
            <p>{{ selectedRecipe.caption }}</p>
          </div>
          <AgStatusBadge :status="badgeStatusFor(selectedRecipe.group)" :label="selectedRecipe.group" />
        </div>

        <div class="docs-endpoint-line">
          <span>{{ selectedRecipe.method }}</span>
          <code>{{ selectedEndpoint }}</code>
        </div>

        <div class="docs-code-head">
          <p class="eyebrow">Curl</p>
          <button type="button" class="ag-button ag-button--primary" @click="copyCurl">
            {{ copyStatus || '复制 curl' }}
          </button>
        </div>
        <pre class="docs-code-block"><code>{{ selectedCurl }}</code></pre>

        <div v-if="selectedBody" class="docs-payload-grid">
          <AgCardBox title="请求体" eyebrow="Payload">
            <pre class="docs-code-block docs-code-block--small"><code>{{ selectedBody }}</code></pre>
          </AgCardBox>
          <AgCardBox title="对接口径" eyebrow="Behavior">
            <div class="docs-behavior-list">
              <div><span>Auth</span><strong>默认不校验，可按页面配置启用</strong></div>
              <div><span>Streaming</span><strong>{{ selectedBody.includes('"stream": true') ? 'SSE stream' : 'JSON response' }}</strong></div>
              <div><span>Failure</span><strong>按模拟器错误分布返回中断或错误</strong></div>
            </div>
          </AgCardBox>
        </div>
      </article>
    </div>
  </section>
</template>

<style scoped>
.docs-workbench {
  display: grid;
  gap: var(--ui-space-base);
  padding: var(--ui-space-base);
  border: 1px solid var(--ui-border);
  border-radius: var(--ui-radius-lg);
  background: var(--ui-color-surface);
  box-shadow: var(--ui-shadow-sm);
}

.docs-tabs,
.docs-recipe-layout,
.docs-payload-grid {
  display: grid;
  gap: var(--ui-space-base);
}

.docs-tabs {
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: var(--ui-space-sm);
}

.docs-tab,
.docs-recipe-button {
  width: 100%;
  min-height: 64px;
  justify-content: space-between;
  gap: var(--ui-space-sm);
  padding: var(--ui-space-md);
  border: 1px solid var(--ui-border);
  border-radius: var(--ui-radius-lg);
  background: var(--ui-color-surface-soft);
  color: var(--ui-text-secondary);
  text-align: left;
  box-shadow: none;
}

.docs-tab {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  align-items: center;
}

.docs-tab small,
.docs-recipe-button small {
  color: var(--ui-text-muted);
  font-size: 12px;
}

.docs-tab.active,
.docs-recipe-button.active {
  border-color: var(--ui-color-primary);
  background: var(--ui-color-primary-soft);
  color: var(--ui-text-primary);
}

.docs-recipe-layout {
  grid-template-columns: minmax(220px, 0.34fr) minmax(0, 1fr);
  align-items: start;
}

.docs-recipe-list,
.docs-recipe-detail,
.docs-behavior-list {
  display: grid;
  gap: var(--ui-space-sm);
}

.docs-recipe-button {
  display: grid;
  align-content: start;
}

.docs-recipe-detail {
  gap: var(--ui-space-base);
  min-width: 0;
  padding: var(--ui-space-base);
  border: 1px solid var(--ui-border);
  border-radius: var(--ui-radius-lg);
  background: var(--ui-color-surface-soft);
}

.docs-recipe-detail__head,
.docs-code-head,
.docs-endpoint-line {
  display: flex;
  justify-content: space-between;
  gap: var(--ui-space-base);
  align-items: flex-start;
}

.docs-recipe-detail p {
  color: var(--ui-text-muted);
  font-size: 13px;
}

.docs-endpoint-line {
  align-items: center;
}

.docs-endpoint-line span {
  min-width: 56px;
  padding: var(--ui-space-xs) var(--ui-space-sm);
  border-radius: var(--ui-radius-md);
  background: var(--ui-color-primary);
  color: var(--ui-text-inverse);
  font-family: var(--ui-font-mono);
  font-size: 12px;
  font-weight: 800;
  text-align: center;
}

.docs-endpoint-line code {
  display: block;
  flex: 1;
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

.docs-code-head {
  align-items: center;
}

.docs-code-block {
  max-height: 420px;
  margin: 0;
  padding: var(--ui-space-base);
  border: 1px solid var(--ui-border);
  border-radius: var(--ui-radius-lg);
  background: var(--ui-color-field);
  color: var(--ui-text-primary);
  font-family: var(--ui-font-mono);
  font-size: 12px;
  line-height: 1.6;
  overflow: auto;
  white-space: pre;
}

.docs-code-block--small {
  max-height: 260px;
}

.docs-payload-grid {
  grid-template-columns: minmax(0, 1.1fr) minmax(320px, 0.9fr);
}

.docs-behavior-list div {
  display: grid;
  gap: var(--ui-space-xs);
  padding: var(--ui-space-md);
  border: 1px solid var(--ui-border);
  border-radius: var(--ui-radius-lg);
  background: var(--ui-color-surface-soft);
}

.docs-behavior-list span {
  color: var(--ui-text-muted);
  font-size: 12px;
}

.docs-behavior-list strong {
  color: var(--ui-text-primary);
  font-size: 13px;
}

@media (max-width: 1180px) {
  .docs-recipe-layout,
  .docs-payload-grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 760px) {
  .docs-tabs {
    grid-template-columns: 1fr;
  }

  .docs-recipe-detail__head,
  .docs-code-head,
  .docs-endpoint-line {
    flex-direction: column;
    align-items: stretch;
  }
}
</style>
