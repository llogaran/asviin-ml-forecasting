import { createApp } from 'vue'
import { createPinia } from 'pinia'
import 'vuetify/styles'
import '@mdi/font/css/materialdesignicons.css'
import { createVuetify } from 'vuetify'
import * as components from 'vuetify/components'
import * as directives from 'vuetify/directives'
import App from './App.vue'
import router from './router'

// Sober palette: sober blues/greys on a light theme (mobile-first managers).
const vuetify = createVuetify({
  components,
  directives,
  theme: {
    defaultTheme: 'soberanaLight',
    themes: {
      soberanaLight: {
        dark: false,
        colors: {
          primary: '#1F3A5F',
          secondary: '#5B6B7F',
          accent: '#2C5F8A',
          background: '#F4F6F9',
          surface: '#FFFFFF',
          error: '#B42318',
          warning: '#B54708',
          success: '#067647',
          info: '#2C5F8A',
        },
      },
    },
  },
  defaults: {
    VBtn: { rounded: 'lg', density: 'comfortable' },
    VCard: { rounded: 'lg', elevation: 2 },
  },
})

const app = createApp(App)
app.use(createPinia())
app.use(router)
app.use(vuetify)
app.mount('#app')
