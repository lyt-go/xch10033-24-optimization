import { createRouter, createWebHistory } from 'vue-router'

import Overview from '@/views/Overview.vue'
import SoilPollutionDashboard from '@/views/SoilPollutionDashboard.vue'
import WorkbenchView from '@/views/WorkbenchView.vue'
import DocketView from '@/views/DocketView.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'overview', component: Overview },
    { path: '/dashboard', name: 'dashboard', component: SoilPollutionDashboard },
    { path: '/publish_docket', name: 'publish-docket', component: DocketView },
    { path: '/:moduleKey', name: 'module', component: WorkbenchView, props: true },
  ],
})

export default router
