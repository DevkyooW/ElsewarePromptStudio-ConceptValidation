import { api } from './client'

export interface User {
  user_id: string
  email: string
  username: string
  nickname: string
  name: string
  role: 'admin' | 'member' | 'viewer'
  status: 'active' | 'invited' | 'disabled'
  is_system_admin: boolean
  group: string
  managed_user_ids: string[]
  managed_groups: string[]
  registration_token_quota: number
  created_at: string
  updated_at: string
  last_login_at: string | null
}

export async function login(email: string, password: string) {
  const response = await api.post('/api/auth/login', { email, password })
  return response.data as { access_token: string; user: User }
}

export async function register(email: string, password: string, name: string, registrationToken = '') {
  const response = await api.post('/api/auth/register', { email, password, name, registration_token: registrationToken })
  return response.data as { access_token: string; user: User }
}

export async function getMe() {
  const response = await api.get('/api/auth/me')
  return response.data.user as User
}

export async function updateMyNickname(nickname: string) {
  const response = await api.patch('/api/auth/me', { nickname })
  return response.data.user as User
}

export async function forgotPassword(email: string) {
  const response = await api.post('/api/auth/password/forgot', { email })
  return response.data as { status: string; reset_token: string | null }
}

export async function resetPassword(email: string, token: string, newPassword: string) {
  await api.post('/api/auth/password/reset', { email, token, new_password: newPassword })
}
