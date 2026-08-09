import { api } from './client'

export type QuotaWindow = 'five_hour' | 'day' | 'week' | 'month' | 'total'
export interface ImageQuotaRule { window: QuotaWindow; limit: number; used: number; remaining: number }
export interface ImageQuotaStatus { user_id: string; unlimited: boolean; allowed: boolean; rules: ImageQuotaRule[] }
export interface ImageQuotaApplication { application_id: string; user_id: string; requested_amount: number; approved_amount?: number | null; status: 'pending' | 'approved' | 'rejected'; created_at: string; reviewed_at?: string | null; reviewed_by?: string | null }

export async function getMyImageQuota(): Promise<{ quota: ImageQuotaStatus; pending_application: ImageQuotaApplication | null }> {
  const response = await api.get('/api/image-quotas/me')
  return response.data
}

export async function applyForImageQuota(requestedAmount: number): Promise<ImageQuotaApplication> {
  const response = await api.post('/api/image-quotas/applications', { requested_amount: requestedAmount })
  return response.data.application
}

export async function listImageQuotaApplications(): Promise<ImageQuotaApplication[]> {
  const response = await api.get('/api/image-quotas/applications')
  return response.data.applications
}

export async function reviewImageQuotaApplication(applicationId: string, approved: boolean, approvedAmount?: number): Promise<ImageQuotaApplication> {
  const response = await api.post(`/api/image-quotas/applications/${applicationId}/review`, { approved, approved_amount: approvedAmount })
  return response.data.application
}

export async function listImageQuotas(): Promise<ImageQuotaStatus[]> {
  const response = await api.get('/api/image-quotas')
  return response.data.quotas
}

export async function updateImageQuotas(userIds: string[], rules: Array<Pick<ImageQuotaRule, 'window' | 'limit'>>, resetUsage = false): Promise<ImageQuotaStatus[]> {
  const response = await api.put('/api/image-quotas', { user_ids: userIds, rules, reset_usage: resetUsage })
  return response.data.quotas
}
