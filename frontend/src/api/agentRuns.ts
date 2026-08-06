import { api } from './client'
import type { AgentRun } from './projects'

export interface GlobalAgentRun extends AgentRun {
  project_id: string
  project_name: string
  created_by?: string
  creator?: { user_id: string; email: string; username: string; nickname: string } | null
  output_count?: number
  plan?: {
    run_type: string
    scenes?: number
    shots?: number
    batches?: number
    batch_prompts?: number
    estimated_seconds?: number
    knowledge?: number
    entity_mapping_proposals?: number
    entries?: number
  } | null
}

export async function listGlobalAgentRuns(limit = 100): Promise<GlobalAgentRun[]> {
  const response = await api.get('/api/agent-runs', { params: { limit } })
  return response.data.runs
}

export async function getGlobalAgentRun(projectId: string, runId: string): Promise<GlobalAgentRun> {
  const response = await api.get(`/api/agent-runs/${projectId}/${runId}`)
  return response.data.run
}

export async function cancelGlobalAgentRun(projectId: string, runId: string): Promise<GlobalAgentRun> {
  const response = await api.post(`/api/agent-runs/${projectId}/${runId}/cancel`)
  return response.data.run
}

export async function deleteGlobalAgentRun(projectId: string, runId: string): Promise<void> {
  await api.delete(`/api/agent-runs/${projectId}/${runId}`)
}
