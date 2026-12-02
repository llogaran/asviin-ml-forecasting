<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { useNotifications } from './stores/notifications'

const route = useRoute()
const notifications = useNotifications()
// The chat view needs the full viewport height; the other views keep the app bar.
const fluid = computed(() => route.name === 'agente')
</script>

<template>
  <v-app>
    <v-app-bar color="primary" flat>
      <v-app-bar-title class="font-weight-bold"> SOBERANA IA </v-app-bar-title>
      <template #append>
        <v-btn to="/" variant="text" prepend-icon="mdi-view-dashboard" aria-label="Panel">
          <span class="d-none d-sm-inline">Panel</span>
        </v-btn>
        <v-btn
          to="/onboarding"
          variant="text"
          prepend-icon="mdi-file-upload"
          aria-label="Mis datos"
        >
          <span class="d-none d-sm-inline">Mis datos</span>
        </v-btn>
        <v-btn to="/agente" variant="text" prepend-icon="mdi-chat-outline" aria-label="Asistente">
          <span class="d-none d-sm-inline">Asistente</span>
        </v-btn>
      </template>
    </v-app-bar>

    <v-main :class="fluid ? 'chat-main' : 'app-main'">
      <v-container :fluid="fluid" :class="fluid ? 'fill-height pa-0' : 'pa-0'">
        <router-view />
      </v-container>
    </v-main>

    <v-snackbar
      v-model="notifications.visible"
      :color="notifications.current?.color || 'info'"
      timeout="5000"
      location="bottom"
    >
      {{ notifications.current?.text }}
      <template #actions>
        <v-btn icon="mdi-close" variant="text" @click="notifications.dismiss()" />
      </template>
    </v-snackbar>
  </v-app>
</template>

<style scoped>
/* Vuetify's v-main padding-top is defeated by spacing classes such as pa-4.
   Reserve the 64px app bar plus a 16px gutter explicitly instead. */
.app-main {
  padding: 80px 16px 16px !important;
}
/* Chat keeps the viewport height but starts below the fixed app bar. */
.chat-main {
  display: flex;
  flex-direction: column;
  height: calc(100vh - 64px);
  height: calc(100dvh - 64px);
  margin-top: 64px;
  padding: 0 !important;
}
</style>
