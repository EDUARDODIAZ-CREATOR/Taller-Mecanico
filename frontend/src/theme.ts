/**
 * Tema del sistema — Material Design 3.
 *
 * La profundidad se comunica con superficies tonales (surface-container-*), no
 * con sombras. Las sombras quedan reservadas para lo flotante: diálogos y menús.
 */
import type { ThemeDefinition } from 'vuetify'

const shared = {
  success: '#1B7F4B',
  warning: '#B45309',
  error: '#B42318',
  info: '#0E6FA8',
} as const

const light: ThemeDefinition = {
  dark: false,
  colors: {
    background: '#F4F6F9',
    surface: '#FFFFFF',
    'surface-light': '#F7F9FB',
    'surface-bright': '#FFFFFF',
    'surface-variant': '#E4E9F0',
    'surface-container-lowest': '#FFFFFF',
    'surface-container-low': '#F7F9FC',
    'surface-container': '#F1F4F8',
    'surface-container-high': '#EBEFF5',
    'surface-container-highest': '#E5EAF1',
    'on-surface-variant': '#5A6474',
    outline: '#C3CBD6',
    'outline-variant': '#E4E9F0',

    primary: '#12557F',
    'primary-darken-1': '#0D4265',
    secondary: '#3F5A73',
    accent: '#D96A0B',
    'accent-darken-1': '#B45309',
    ...shared,
  },
  variables: {
    'border-color': '#0F172A',
    'border-opacity': 0.09,
    'border-radius-root': '14px',
    'high-emphasis-opacity': 0.92,
    'medium-emphasis-opacity': 0.68,
    'disabled-opacity': 0.42,
    'idle-opacity': 0.05,
    'hover-opacity': 0.05,
    'focus-opacity': 0.12,
    'selected-opacity': 0.08,
    'activated-opacity': 0.12,
  },
}

const dark: ThemeDefinition = {
  dark: true,
  colors: {
    background: '#0F1419',
    surface: '#161C23',
    'surface-light': '#1C242C',
    'surface-bright': '#222B34',
    'surface-variant': '#28323C',
    'surface-container-lowest': '#0B0F13',
    'surface-container-low': '#141A20',
    'surface-container': '#181F26',
    'surface-container-high': '#1D252D',
    'surface-container-highest': '#232C35',
    'on-surface-variant': '#9AA6B4',
    outline: '#3A4650',
    'outline-variant': '#28323C',

    primary: '#5FA8D8',
    'primary-darken-1': '#7FBCE4',
    secondary: '#8FA5B8',
    accent: '#F59240',
    'accent-darken-1': '#FFAB5E',
    success: '#4ADE80',
    warning: '#FBBF24',
    error: '#F87171',
    info: '#38BDF8',
  },
  variables: {
    'border-color': '#FFFFFF',
    'border-opacity': 0.1,
    'border-radius-root': '14px',
    'high-emphasis-opacity': 1,
    'medium-emphasis-opacity': 0.72,
    'disabled-opacity': 0.45,
  },
}

export const themes = { light, tallerLight: light, tallerDark: dark }