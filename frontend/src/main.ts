import { createApp } from 'vue'
import 'vuetify/styles'
import '@mdi/font/css/materialdesignicons.css'
import { createVuetify } from 'vuetify'
import App from './App.vue'
import { themes } from './theme'

const guardado = localStorage.getItem('taller_tema')
const solicitado = guardado === 'oscuro' ? 'tallerDark' : guardado === 'claro' ? 'tallerLight' : 'tallerLight'
// Si el tema guardado no existe en el catálogo se usa el claro, para no dejar la app en blanco.
const defaultTheme = solicitado in themes ? solicitado : 'tallerLight'

createApp(App).use(createVuetify({
  theme: {
    defaultTheme,
    themes,
    // Debe coincidir con el nonce de la CSP en _headers / vite.config.ts.
    cspNonce: 'taller-mecanico-csp',
  },
  defaults: {
    VCard: { rounded: 'lg' },
    VSheet: { rounded: 'lg' },
    VTextField: { variant: 'outlined', density: 'comfortable', color: 'primary', hideDetails: 'auto' },
    VTextarea: { variant: 'outlined', density: 'comfortable', color: 'primary' },
    VSelect: { variant: 'outlined', density: 'comfortable', color: 'primary', hideDetails: 'auto' },
    VAutocomplete: { variant: 'outlined', density: 'comfortable', color: 'primary', hideDetails: 'auto' },
    VBtn: { rounded: 'lg' },
    VChip: { rounded: 'lg' },
    VAlert: { rounded: 'lg' },
    VDialog: { scrollable: true },
    VTooltip: { location: 'top' },
  },
})).mount('#app')