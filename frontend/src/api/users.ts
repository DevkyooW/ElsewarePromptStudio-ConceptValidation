import { api } from './client'
import type { User } from './auth'

export async function listUsers(): Promise<User[]> {
  const response = await api.get('/api/users/')
  return response.data.users
}

export async function createUser(data: {
  email: string
  name: string
  nickname?: string
  password: string
  role: 'admin' | 'member' | 'viewer'
  group?: string
}): Promise<User> {
  const response = await api.post('/api/users/', data)
  return response.data.user
}

export async function updateUser(
  userId: string,
  data: Partial<Pick<User, 'name' | 'nickname' | 'role' | 'status' | 'group' | 'managed_user_ids' | 'managed_groups' | 'registration_token_quota'>> & { password?: string },
): Promise<User> {
  const response = await api.put(`/api/users/${userId}`, data)
  return response.data.user
}

export interface PasswordResetToken {
  token_id: string
  user_id: string
  issued_by: string
  created_at: string
  expires_at: string
  used_at: string | null
  revoked_at: string | null
  token?: string
  token_type: 'password_reset' | 'registration'
}

export async function issuePasswordResetToken(userId: string, expiresAt?: string): Promise<PasswordResetToken> {
  const response = await api.post(`/api/users/${userId}/password-reset-tokens`, { expires_at: expiresAt || null })
  return response.data.token
}

export async function listPasswordResetTokens(): Promise<PasswordResetToken[]> {
  const response = await api.get('/api/users/tokens')
  return response.data.tokens
}

export async function revokePasswordResetToken(tokenId: string) {
  await api.post(`/api/users/tokens/${tokenId}/revoke`)
}

export async function issueRegistrationToken(expiresAt?: string): Promise<PasswordResetToken> {
  const response = await api.post('/api/users/registration-tokens', { expires_at: expiresAt || null })
  return response.data.token
}

export async function deleteUser(userId: string) {
  await api.delete(`/api/users/${userId}`)
}
