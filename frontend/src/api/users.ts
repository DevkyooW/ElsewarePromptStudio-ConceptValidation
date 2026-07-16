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
}): Promise<User> {
  const response = await api.post('/api/users/', data)
  return response.data.user
}

export async function updateUser(
  userId: string,
  data: Partial<Pick<User, 'name' | 'nickname' | 'role' | 'status'>> & { password?: string },
): Promise<User> {
  const response = await api.put(`/api/users/${userId}`, data)
  return response.data.user
}
