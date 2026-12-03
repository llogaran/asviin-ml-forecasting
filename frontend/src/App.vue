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
      <v-app-bar-title class="cabal-title">
        <span class="cabal-brand">
          <img
            src="/favicon.svg"
            alt=""
            aria-hidden="true"
            class="cabal-mark"
            width="28"
            height="28"
          />
          <span class="cabal-lockup">
            <span class="cabal-wordmark">CABAL</span>
            <span class="cabal-endorsement">por Soberana IA</span>
          </span>
        </span>
      </v-app-bar-title>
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

<style>
/* Vuetify's typography utilities hardcode Roboto and win over inherited
   styles, so the CABAL stacks must be applied to those classes explicitly. */
.v-application,
.v-application .text-subtitle-1,
.v-application .text-subtitle-2,
.v-application .text-body-1,
.v-application .text-body-2,
.v-application .text-button,
.v-application .text-caption,
.v-application .text-overline {
  font-family: var(
    --cabal-font-body,
    'Inter',
    system-ui,
    -apple-system,
    'Segoe UI',
    Roboto,
    sans-serif
  );
}

.v-application .text-h1,
.v-application .text-h2,
.v-application .text-h3,
.v-application .text-h4,
.v-application .text-h5,
.v-application .text-h6 {
  font-family: var(--cabal-font-display, 'Plus Jakarta Sans', 'Inter', system-ui, sans-serif);
}
</style>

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

/* Brand lockup: CABAL leads, the company endorsement stays small. */
.cabal-title {
  flex: 0 1 auto;
  min-width: 0;
  line-height: 1;
}
.cabal-brand {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
  line-height: 1;
}
.cabal-mark {
  width: 28px;
  height: 28px;
  border-radius: 6px;
  flex: 0 0 auto;
}
.cabal-lockup {
  display: inline-flex;
  flex-direction: column;
  justify-content: center;
  min-width: 0;
  line-height: 1;
}
.cabal-wordmark {
  font-family: var(--cabal-font-display, 'Plus Jakarta Sans', 'Inter', system-ui, sans-serif);
  font-size: 1.3rem;
  font-weight: 700;
  letter-spacing: 0.04em;
  white-space: nowrap;
}
.cabal-endorsement {
  margin-top: 3px;
  font-size: 0.625rem;
  font-weight: 500;
  letter-spacing: 0.04em;
  line-height: 1.1;
  opacity: 0.78;
  white-space: nowrap;
}

@media (max-width: 600px) {
  .cabal-wordmark {
    font-size: 1.1rem;
    letter-spacing: 0.03em;
  }
  .cabal-endorsement {
    margin-top: 2px;
    font-size: 0.5625rem;
  }
}
</style>
