import {ref} from 'vue'
import {fetchMockerMonitoringOverview, type MockerMonitoringQuery} from '../api'
import type {MockerMonitoringOverview} from '../types'

export function useMockerMonitoring() {
  const overview = ref<MockerMonitoringOverview | null>(null)
  const loading = ref(false)
  const errorMessage = ref('')

  async function load(query: MockerMonitoringQuery) {
    loading.value = true
    errorMessage.value = ''
    try {
      overview.value = await fetchMockerMonitoringOverview(query)
    } catch (error) {
      errorMessage.value = error instanceof Error ? error.message : 'Unable to load model mocker monitoring data.'
    } finally {
      loading.value = false
    }
  }

  return {
    overview,
    loading,
    errorMessage,
    load
  }
}
