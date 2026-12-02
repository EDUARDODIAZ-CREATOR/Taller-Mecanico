import axios from 'axios'

export const apiBaseUrl = (import.meta.env.VITE_API_URL as string | undefined)?.replace(/\/$/, '') || 'http://127.0.0.1:8000'
export const api = axios.create({ baseURL: apiBaseUrl })
api.interceptors.request.use(config => { const token = localStorage.getItem('taller_token'); if (token) config.headers.Authorization = `Bearer ${token}`; return config })

// Las imágenes de /uploads requieren sesión: el token viaja en la URL porque <img> no envía cabeceras.
export function withAuthToken(path: string | null | undefined) {
  if (!path) return ''
  if (/^(?:[a-z][a-z0-9+.-]*:|\/\/)/i.test(path)) return path
  const token = localStorage.getItem('taller_token')
  if (!token) return apiBaseUrl + path
  const separator = path.includes('?') ? '&' : '?'
  return `${apiBaseUrl}${path}${separator}token=${encodeURIComponent(token)}`
}
