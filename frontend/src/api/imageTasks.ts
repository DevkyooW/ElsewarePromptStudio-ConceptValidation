import { api } from './client'

export interface ImageTaskAsset { name: string; path: string; media_type?: string; size_bytes?: number; revised_prompt?: string }
export interface ImageTask {
  task_id: string
  user_id: string
  source: string
  status: 'queued' | 'running' | 'completed' | 'failed'
  progress: number
  prompt: string
  references: ImageTaskAsset[]
  outputs: ImageTaskAsset[]
  settings: Record<string, unknown>
  error: string | null
  created_at: string
  updated_at: string
  provider?: { provider_id: string; name: string }
  model_display?: string
  submitted_by?: { user_id: string; nickname: string; email: string }
  task_type?: 'group'
  parent_id?: string
  child_ids?: string[]
}

export async function createImageTaskGroup(childIds: string[], prompt: string): Promise<ImageTask> {
  const response = await api.post('/api/image-tasks/groups', { child_ids: childIds, prompt })
  return response.data.task
}

export async function listImageTasks(): Promise<ImageTask[]> {
  const response = await api.get('/api/image-tasks', { params: { _: Date.now() } })
  return response.data.tasks
}

export async function getImageTask(taskId: string): Promise<ImageTask> {
  const response = await api.get(`/api/image-tasks/${taskId}`, { params: { _: Date.now() } })
  return response.data.task
}

export async function fetchImageTaskAsset(taskId: string, kind: 'reference' | 'output', index: number): Promise<Blob> {
  const response = await api.get(`/api/image-tasks/${taskId}/${kind}/${index}`, { responseType: 'blob' })
  return response.data
}
