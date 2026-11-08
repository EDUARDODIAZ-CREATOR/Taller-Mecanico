import axios from 'axios'

export const apiBaseUrl = (import.meta.env.VITE_API_URL as string | undefined)?.replace(/\/$/, '') || 'http://127.0.0.1:8000'
export const api = axios.create({ baseURL: apiBaseUrl })
api.interceptors.request.use(config => { const token = localStorage.getItem('taller_token'); if (token) config.headers.Authorization = `Bearer ${token}`; return config })
