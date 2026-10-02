import { createApp } from 'vue'
import 'vuetify/styles'
import '@mdi/font/css/materialdesignicons.css'
import { createVuetify } from 'vuetify'
import App from './App.vue'

const tallerTheme = {
  dark: false,
  colors: {
    background: '#EEF2F6',
    surface: '#FFFFFF',
    'surface-variant': '#E3E9EF',
    primary: '#12557F',
    'primary-darken-1': '#0D3E5E',
    secondary: '#334155',
    accent: '#E8710A',
    'accent-darken-1': '#C25F07',
    info: '#0369A1',
    success: '#15803D',
    warning: '#B45309',
    error: '#B91C1C',
  },
}

createApp(App).use(createVuetify({
  theme: {
    defaultTheme: 'taller',
    themes: { taller: tallerTheme },
  },
  defaults: {
    VCard: { rounded: 'lg' },
    VTextField: { variant: 'outlined', density: 'comfortable', color: 'primary' },
    VTextarea: { variant: 'outlined', density: 'comfortable', color: 'primary' },
    VSelect: { variant: 'outlined', density: 'comfortable', color: 'primary' },
    VBtn: { rounded: 'lg' },
  },
})).mount('#app')
