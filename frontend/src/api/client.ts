import axios from 'axios'

const API_BASE = import.meta.env.VITE_API_URL || ''

export const api = axios.create({
  baseURL: API_BASE,
  timeout: 30000,
})

// Add auth header interceptor
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

// Handle errors
api.interceptors.response.use(
  response => response,
  error => {
    const requestUrl = String(error.config?.url || '')
    const isCredentialSubmission = requestUrl.endsWith('/api/auth/login') || requestUrl.endsWith('/api/auth/register')
    if (error.response?.status === 401 && !isCredentialSubmission) {
      localStorage.removeItem('token')
      if (window.location.pathname !== '/login') {
        window.location.replace('/login')
      }
    }
    return Promise.reject(error)
  }
)
