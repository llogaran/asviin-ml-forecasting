import { createApp } from 'vue'
import { createPinia } from 'pinia'
import 'vuetify/styles'
import '@mdi/font/css/materialdesignicons.css'
import { createVuetify } from 'vuetify'
import * as components from 'vuetify/components'
import * as directives from 'vuetify/directives'
import App from './App.vue'
import router from './router'

// CABAL typography: Plus Jakarta Sans for display/KPI, Inter for body copy.
const CABAL_FONT_BODY = "'Inter', system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif"
const CABAL_FONT_DISPLAY = "'Plus Jakarta Sans', 'Inter', system-ui, sans-serif"

// CABAL palette: deep petroleum blue, functional cobalt and the severity
// traffic light from docs/BRAND.md (mobile-first managers, high-glare counters).
const vuetify = createVuetify({
  components,
  directives,
  theme: {
    defaultTheme: 'cabalLight',
    themes: {
      cabalLight: {
        dark: false,
        colors: {
          primary: '#0F2537',
          secondary: '#1D63ED',
          accent: '#1D63ED',
          background: '#FFFFFF',
          surface: '#F4F6F8',
          'on-surface': '#1C2128',
          error: '#CF222E',
          warning: '#BF8700',
          success: '#1A7F37',
          info: '#1D63ED',
        },
        variables: {
          'border-color': '#D0D7DE',
        },
      },
    },
  },
  defaults: {
    // VApp is the tree root: setting the body font here lets every view inherit
    // it, including plain HTML nodes that do not use a Vuetify text class.
    // The display stack travels as a CSS custom property for App.vue headings.
    VApp: {
      style: {
        fontFamily: CABAL_FONT_BODY,
        '--cabal-font-body': CABAL_FONT_BODY,
        '--cabal-font-display': CABAL_FONT_DISPLAY,
      },
    },
    VBtn: { rounded: 'lg', density: 'comfortable' },
    VCard: { rounded: 'lg', elevation: 2 },
  },
})

const app = createApp(App)
app.use(createPinia())
app.use(router)
app.use(vuetify)
app.mount('#app')
