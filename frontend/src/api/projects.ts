import { api } from './client'
import type { ProjectConfig } from '@/lib/projectConfig'

export interface ProjectMember {
  user_id: string
  role: 'owner' | 'editor' | 'viewer'
  capabilities: ProjectCapability[]
  added_at: string
}

export type ProjectCapability =
  | 'script:read' | 'script:write' | 'knowledge:read' | 'knowledge:write'
  | 'assets:read' | 'assets:write' | 'prompts:read' | 'prompts:write'
  | 'annotations:read' | 'annotations:write' | 'agent:run'

export interface Project {
  project_id: string
  name: string
  project_type: string
  description: string
  owner_id: string
  members: Record<string, ProjectMember>
  member_profiles: Record<string, { username: string; nickname: string; email: string }>
  config: ProjectConfig
  created_at: string
  start_date: string | null
  target_end_date: string | null
  updated_at: string
  storage_bytes: number
}

export async function listProjects(): Promise<Project[]> {
  const response = await api.get('/api/projects/')
  return response.data.projects
}

export async function getProject(projectId: string): Promise<Project> {
  const response = await api.get(`/api/projects/${projectId}`)
  return response.data.project
}

export async function createProject(data: {
  name: string
  project_type: string
  description: string
  start_date?: string
  target_end_date?: string
  config: ProjectConfig
}): Promise<Project> {
  const response = await api.post('/api/projects/', projectPayload(data))
  return response.data.project
}

export async function updateProject(projectId: string, data: {
  name: string
  project_type: string
  description: string
  start_date?: string
  target_end_date?: string
  config: ProjectConfig
}): Promise<Project> {
  const response = await api.put(`/api/projects/${projectId}`, projectPayload(data))
  return response.data.project
}

function projectPayload(data: {
  name: string
  project_type: string
  description: string
  start_date?: string
  target_end_date?: string
  config: ProjectConfig
}) {
  return {
    ...data,
    // Native date inputs return an empty string when unset, but the API expects
    // an ISO date or null. Omitting the field preserves the optional API value.
    start_date: data.start_date || undefined,
    target_end_date: data.target_end_date || undefined,
  }
}

export async function deleteProject(projectId: string): Promise<void> {
  await api.delete(`/api/projects/${projectId}`)
}

export async function addProjectMember(
  projectId: string,
  email: string,
  role: 'editor' | 'viewer',
  capabilities: ProjectCapability[],
): Promise<Project> {
  const response = await api.post(`/api/projects/${projectId}/members`, { email, role, capabilities })
  return response.data.project
}

export async function updateProjectMember(projectId: string, userId: string, role: 'editor' | 'viewer', capabilities: ProjectCapability[]): Promise<Project> {
  const response = await api.put(`/api/projects/${projectId}/members/${userId}`, { role, capabilities })
  return response.data.project
}

export async function removeProjectMember(projectId: string, userId: string): Promise<void> {
  await api.delete(`/api/projects/${projectId}/members/${userId}`)
}

export interface Workspace {
  script: { title: string; content: string; updated_at: string }
  scenes: Array<{
    scene_id: string
    episode: number
    scene_number: number
    title: string
    summary: string
    shots: Array<{ shot_id: string; order: number; description: string; camera: string; duration_seconds: number }>
  }>
  knowledge: Array<{ knowledge_id: string; title: string; content: string; kind: string; tags: string[]; asset_ids: string[] }>
  assets: Array<{ asset_id: string; filename: string; media_type: string; size_bytes: number; associations: AssetAssociation[] }>
  generated_prompts: Array<{ prompt_id: string; scene_id: string; shot_id: string; content: string; generated_at: string; annotation_id?: string | null }>
  agent_runs: AgentRun[]
}

export interface AgentRun {
  run_id: string
  skill_id: string
  provider_id: string
  engine: string
  model: string
  status: 'running' | 'completed' | 'failed'
  created_at: string
  finished_at?: string
  error?: string
  output?: Array<{ at: string; content: string }>
}

export interface WorkspaceResponse { workspace: Workspace; capabilities: ProjectCapability[] }

export async function getWorkspace(projectId: string): Promise<WorkspaceResponse> {
  const response = await api.get(`/api/projects/${projectId}/workspace`)
  return response.data
}

export async function saveScript(projectId: string, title: string, content: string): Promise<Workspace> {
  const response = await api.put(`/api/projects/${projectId}/script`, { title, content })
  return response.data.workspace
}

export async function importScript(projectId: string, file: File): Promise<Workspace> {
  const body = new FormData()
  body.append('file', file)
  const response = await api.post(`/api/projects/${projectId}/script/import`, body)
  return response.data.workspace
}

export async function analyzeScript(projectId: string, useAi = true): Promise<Workspace> {
  const response = await api.post(`/api/projects/${projectId}/script/analyze`, { use_ai: useAi })
  return response.data.workspace
}

export async function addKnowledge(projectId: string, title: string, content: string, kind: string, tags: string[], assetIds: string[]): Promise<void> {
  await api.post(`/api/projects/${projectId}/knowledge`, { title, content, kind, tags, asset_ids: assetIds })
}

export interface AssetAssociation {
  association_id: string
  episode_start: number | null
  episode_end: number | null
  scene_id: string | null
  knowledge_id: string | null
  entity_type: 'character' | 'scene' | 'prop' | 'voice_reference' | 'asset'
  entity_title: string
}

export interface AssetCatalog {
  episodes: number[]
  scenes: Array<{ scene_id: string; episode: number; scene_number: number; title: string }>
  knowledge: Array<{ knowledge_id: string; kind: string; title: string }>
}

export async function uploadAsset(projectId: string, file: File): Promise<Workspace['assets'][number]> {
  const body = new FormData()
  body.append('file', file)
  const response = await api.post(`/api/projects/${projectId}/assets`, body)
  return response.data.asset
}

export async function getAssetCatalog(projectId: string): Promise<AssetCatalog> {
  const response = await api.get(`/api/projects/${projectId}/assets/catalog`)
  return response.data
}

export async function addAssetAssociation(projectId: string, assetId: string, association: Omit<AssetAssociation, 'association_id'>): Promise<void> {
  await api.post(`/api/projects/${projectId}/assets/${assetId}/associations`, association)
}

export async function removeAssetAssociation(projectId: string, assetId: string, associationId: string): Promise<void> {
  await api.delete(`/api/projects/${projectId}/assets/${assetId}/associations/${associationId}`)
}

export async function updateAssetAssociation(projectId: string, assetId: string, associationId: string, association: Omit<AssetAssociation, 'association_id'>): Promise<void> {
  await api.put(`/api/projects/${projectId}/assets/${assetId}/associations/${associationId}`, association)
}

function saveDownload(data: Blob, filename: string) {
  const url = URL.createObjectURL(data)
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = filename
  anchor.click()
  URL.revokeObjectURL(url)
}

export async function downloadProject(projectId: string): Promise<void> {
  const response = await api.get(`/api/projects/${projectId}/download`, { responseType: 'blob' })
  saveDownload(response.data, 'project.zip')
}

export async function downloadProjectScope(projectId: string, episodeNumbers: number[], sceneIds: string[]): Promise<void> {
  const response = await api.post(`/api/projects/${projectId}/download/scope`, { episode_numbers: episodeNumbers, scene_ids: sceneIds }, { responseType: 'blob' })
  saveDownload(response.data, 'selected-project-materials.zip')
}

export async function downloadScript(projectId: string): Promise<void> {
  const response = await api.get(`/api/projects/${projectId}/script/download`, { responseType: 'blob' })
  saveDownload(response.data, 'script.md')
}

export async function downloadKnowledge(projectId: string, ids: string[] = []): Promise<void> {
  const response = await api.get(`/api/projects/${projectId}/knowledge/download`, { params: ids.length ? { ids: ids.join(',') } : undefined, responseType: 'blob' })
  saveDownload(response.data, 'knowledge-base.md')
}

export async function downloadPrompts(projectId: string, ids: string[] = []): Promise<void> {
  const response = await api.get(`/api/projects/${projectId}/prompts/download`, { params: ids.length ? { ids: ids.join(',') } : undefined, responseType: 'blob' })
  saveDownload(response.data, 'generated-prompts.md')
}

export async function downloadAsset(projectId: string, assetId: string, filename: string): Promise<void> {
  const response = await api.get(`/api/projects/${projectId}/assets/${assetId}/download`, { responseType: 'blob' })
  saveDownload(response.data, filename)
}

export async function downloadAssets(projectId: string, assetIds: string[]): Promise<void> {
  const response = await api.post(`/api/projects/${projectId}/assets/download`, { asset_ids: assetIds }, { responseType: 'blob' })
  saveDownload(response.data, 'assets.zip')
}

export async function generatePrompt(projectId: string, sceneId: string, shotId?: string, useAi = true): Promise<void> {
  await api.post(`/api/projects/${projectId}/prompts/generate`, { scene_id: sceneId, shot_id: shotId, use_ai: useAi })
}

export interface AgentEngine { id: 'native' | 'opencode' | 'claude-code'; label: string }

export async function listAgentEngines(projectId: string): Promise<AgentEngine[]> {
  const response = await api.get(`/api/projects/${projectId}/agents/engines`)
  return response.data.engines
}

export async function runScriptAnalysisAgent(projectId: string, engine = 'native'): Promise<AgentRun> {
  const response = await api.post(`/api/projects/${projectId}/agents/script-analysis`, { engine })
  return response.data.run
}

export async function getAgentRun(projectId: string, runId: string): Promise<AgentRun> {
  const response = await api.get(`/api/projects/${projectId}/agents/runs/${runId}`)
  return response.data.run
}
