import type {RouteRecordRaw} from 'vue-router'
import DashboardPage from '../modules/dashboard/pages/DashboardPage.vue'
import ComparePage from '../modules/compare/pages/ComparePage.vue'
import InspectionPage from '../modules/inspection/pages/InspectionPage.vue'
import HistoryPage from '../modules/history/pages/HistoryPage.vue'
import ModelRegistryPage from '../modules/models/pages/ModelRegistryPage.vue'
import ModelMockerPage from '../modules/mockers/pages/ModelMockerPage.vue'
import MockerMonitoringPage from '../modules/monitoring/pages/MockerMonitoringPage.vue'
import DocsPage from '../modules/docs/pages/DocsPage.vue'

export type AppRouteName = 'dashboard' | 'compare' | 'inspection' | 'models' | 'mockers' | 'monitoring' | 'docs' | 'history' | 'workbench-legacy'

export type AppNavigationItem = {
  name: AppRouteName
  path: string
  title: string
  navLabel: string
  showInSidebar: boolean
  component?: RouteRecordRaw['component']
  redirect?: string | { name: AppRouteName }
}

export const appNavigationItems: AppNavigationItem[] = [
  {
    name: 'dashboard',
    path: '/dashboard',
    title: 'Dashboard',
    navLabel: 'Dashboard',
    showInSidebar: true,
    component: DashboardPage
  },
  {
    name: 'compare',
    path: '/compare',
    title: '对比测试',
    navLabel: '对比测试',
    showInSidebar: true,
    component: ComparePage
  },
  {
    name: 'inspection',
    path: '/inspection',
    title: '模型巡检',
    navLabel: '模型巡检',
    showInSidebar: true,
    component: InspectionPage
  },
  {
    name: 'models',
    path: '/models',
    title: '模型管理',
    navLabel: '模型管理',
    showInSidebar: true,
    component: ModelRegistryPage
  },
  {
    name: 'mockers',
    path: '/mockers',
    title: '模型模拟器',
    navLabel: '模型模拟器',
    showInSidebar: true,
    component: ModelMockerPage
  },
  {
    name: 'monitoring',
    path: '/monitoring',
    title: '模型监控',
    navLabel: '模型监控',
    showInSidebar: true,
    component: MockerMonitoringPage
  },
  {
    name: 'docs',
    path: '/docs',
    title: '接入文档',
    navLabel: '接入文档',
    showInSidebar: true,
    component: DocsPage
  },
  {
    name: 'history',
    path: '/history',
    title: '历史记录',
    navLabel: '历史记录',
    showInSidebar: true,
    component: HistoryPage
  },
  {
    name: 'workbench-legacy',
    path: '/workbench',
    title: '旧工作台',
    navLabel: '旧工作台',
    showInSidebar: false,
    redirect: { name: 'compare' }
  }
]

export const sidebarNavigationItems = appNavigationItems.filter(item => item.showInSidebar)
