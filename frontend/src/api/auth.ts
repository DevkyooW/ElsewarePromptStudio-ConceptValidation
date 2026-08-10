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
  preferences: AccountPreferences
  created_at: string
  updated_at: string
  last_login_at: string | null
}

export interface AccountPreferences {
  background_theme: 'light' | 'dark' | 'system'
  accent_color: 'clay' | 'sage' | 'mist' | 'mauve' | 'ochre' | 'custom'
  custom_accent_hsl: string
  ai_provider_mode: '9router' | 'custom'
  custom_provider_protocol: 'openai' | 'openai-chat' | 'openai-responses' | 'anthropic' | 'gemini'
  custom_provider_endpoint: string
  custom_provider_use_full_endpoint: boolean
  custom_provider_api_key: string
  custom_provider_name: string
  custom_provider_models: { tier_1: string; tier_2: string; tier_3: string }
  agent_yolo_mode: boolean
  imagegen_mode?: 'default' | 'custom'
  imagegen_endpoint?: string
  imagegen_api_key?: string
  imagegen_model?: string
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

export async function updateMyPreferences(preferences: Partial<AccountPreferences>) {
  const response = await api.patch('/api/auth/me/preferences', { preferences })
  return response.data as { preferences: AccountPreferences; user: User }
}

export async function exportMyPreferences(includeSecrets = false) {
  const response = await api.get('/api/auth/me/preferences/export', { params: { include_secrets: includeSecrets } })
  return response.data
}

export async function importMyPreferences(backup: unknown) {
  const response = await api.post('/api/auth/me/preferences/import', { backup })
  return response.data as { preferences: AccountPreferences; user?: User }
}

export async function resetMyPreferences() {
  const response = await api.delete('/api/auth/me/preferences')
  return response.data as { preferences: AccountPreferences }
}

export async function forgotPassword(email: string) {
  const response = await api.post('/api/auth/password/forgot', { email })
  return response.data as { status: string; reset_token: string | null }
}

export async function resetPassword(email: string, token: string, newPassword: string) {
  await api.post('/api/auth/password/reset', { email, token, new_password: newPassword })
}
