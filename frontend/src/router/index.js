import { createRouter, createWebHistory } from 'vue-router'
import Dashboard from '../views/Dashboard.vue'
import Onboarding from '../views/Onboarding.vue'
import Agent from '../views/Agent.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'panel', component: Dashboard },
    { path: '/onboarding', name: 'onboarding', component: Onboarding },
    { path: '/agente', name: 'agente', component: Agent },
    { path: '/:pathMatch(.*)*', redirect: '/' },
  ],
})

export default router
