import {createRouter, createWebHashHistory, type RouteRecordRaw} from 'vue-router'
import {appNavigationItems} from '../app/navigation'

const routes: RouteRecordRaw[] = [
  { path: '/', redirect: { name: 'dashboard' } },
  ...appNavigationItems.map<RouteRecordRaw>(item => item.redirect
    ? {
        name: item.name,
        path: item.path,
        redirect: item.redirect,
        meta: { title: item.title }
      }
    : {
        name: item.name,
        path: item.path,
        component: item.component!,
        meta: { title: item.title }
      })
]

const router = createRouter({
  history: createWebHashHistory(),
  routes
})

export default router
