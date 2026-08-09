import { api } from './client'

export type QuotaWindow = 'five_hour' | 'day' | 'week' | 'month' | 'total'
export interface ImageQuotaRule { window: QuotaWindow; limit: number; used: number; remaining: number }
export interface ImageQuotaStatus { user_id: string; unlimited: boolean; allowed: boolean; rules: ImageQuotaRule[] }

export async function listImageQuotas(): Promise<ImageQuotaStatus[]> {
  const response = await api.get('/api/image-quotas')
  return response.data.quotas
}

export async function updateImageQuotas(userIds: string[], rules: Array<Pick<ImageQuotaRule, 'window' | 'limit'>>, resetUsage = false): Promise<ImageQuotaStatus[]> {
  const response = await api.put('/api/image-quotas', { user_ids: userIds, rules, reset_usage: resetUsage })
  return response.data.quotas
}
