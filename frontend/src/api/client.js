import axios from 'axios'
import { useNotifications } from '../stores/notifications'

// Single HTTP client for the whole app. In dev, Vite proxies /api to FastAPI;
// in production nginx does it, so the base URL never changes.
const client = axios.create({
  baseURL: '/api/v1',
  timeout: 60000,
  headers: { 'Content-Type': 'application/json' },
})

function messageFor(error) {
  const detail = error?.response?.data?.detail
  if (typeof detail === 'string' && detail.trim()) return detail
  if (Array.isArray(detail) && detail.length) {
    const first = detail[0]
    const field = first?.loc?.slice(-1)[0]
    return field ? `Campo inválido: ${field}` : 'Solicitud inválida.'
  }
  if (error?.response) {
    return `Error ${error.response.status} al contactar el servidor.`
  }
  if (error?.request) {
    return 'No hubo respuesta del servidor; verifica que la API esté corriendo.'
  }
  return error?.message || 'Error inesperado.'
}

// One interceptor, one toast: every 4xx/5xx surfaces to the user in Spanish.
client.interceptors.response.use(
  (response) => response,
  (error) => {
    const notifications = useNotifications()
    notifications.push({ text: messageFor(error), color: 'error' })
    return Promise.reject(error)
  },
)

export default client
