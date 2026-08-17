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
  member_profiles: Record<string, { user_id: string; username: string; nickname: string; email: string }>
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
  script: { title: string; content: string; updated_at: string; revision_id?: string; sha256?: string }
  script_revisions: Array<{
    revision_id: string
    revision_number: number
    title: string
    content?: string
    sha256: string
    source_type: string
    source_filename?: string | null
    created_at: string
    immutable: boolean
  }>
  active_script_revision_id: string | null
  script_draft: null | { draft_id: string; base_revision_id: string; revision_number: number; title: string; content: string; created_at: string; source_filename?: string | null }
  source_registry: {
    registry_version: string
    active_revision_id?: string
    strict_anchors: Array<{ anchor_id: string; kind: 'character_name' | 'dialogue'; exact_text: string }>
    scene_mentions: Array<{ mention_id: string; exact_text: string; entity_id: string | null; mapping_status: string }>
    special_term_mentions: Array<{ mention_id: string; exact_text: string; entity_id?: string | null; mapping_status?: string }>
    entity_mapping_proposals: Array<{ proposal_id: string; entity_type: string; proposed_entity_label: string; variants: string[]; confidence: number; rationale: string; status: string; source_run_id?: string }>
  }
  scenes: Array<{
    scene_id: string
    episode: number
    scene_number: number
    display_label?: string
    title: string
    source_title?: string
    resolved_title?: string
    location_resolution_status?: string
    continuation_of_source_scene_number?: number | null
    summary: string
    script_revision_id?: string | null
    target_script_revision_id?: string | null
    script_change_affected?: boolean
    revision_alignment_status?: 'current' | 'needs_review' | 'ignored'
    narrative_goal?: string
    conflict?: string
    emotional_shift?: string
    continuity_notes?: string
    characters?: string[]
    props?: string[]
    special_terms?: string[]
    shots: Array<{
      shot_id: string
      order: number
      description: string
      camera: string
      duration_seconds: number
      task?: string
      shot_size?: string
      camera_position?: string
      camera_movement?: string
      action_chain?: string
      opening_state?: string
      continuity_carrier?: string
      dialogue_covered?: string[]
      vfx_markers?: string[]
      source_run_id?: string | null
    }>
    batches?: Array<{ batch_index: number; shot_orders: number[]; estimated_seconds: number }>
  }>
  knowledge: Array<{ knowledge_id: string; title: string; content: string; kind: string; tags: string[]; asset_ids: string[] }>
  assets: Array<{ asset_id: string; filename: string; media_type: string; size_bytes: number; associations: AssetAssociation[] }>
  generated_prompts: Array<{
    prompt_id: string
    scene_id: string | null
    shot_id: string | null
    content: string
    generated_at: string
    annotation_id?: string | null
    episode?: number
    batch_index?: number
    shot_orders?: number[]
    estimated_seconds?: number
    metadata?: Record<string, unknown>
    model_used?: string
    source_run_id?: string | null
  }>
  agent_runs: AgentRun[]
}

export interface AgentRun {
  run_id: string
  skill_id: string
  provider_id: string
  engine: string
  model: string
  status: 'running' | 'completed' | 'failed' | 'cancelled'
  progress?: number
  progress_message?: string
  run_type?: 'scene_analysis' | 'semantic_breakdown' | 'manual_scene_refinement' | 'script_revision_edit' | 'shot_design' | 'prompt_generation' | 'vfx_import'
  scene_numbers?: number[]
  scene_ids?: string[]
  conversation_messages?: Array<{ role: 'user' | 'assistant'; content: string; at: string }>
  created_at: string
  finished_at?: string
  error?: string
  output?: Array<{ at: string; content: string }>
  script_revision_id?: string | null
  skill_snapshot?: { skill_id: string; title: string; version: string; digest: string; stages: string[] }
  contract_snapshot?: Record<string, unknown>
  result?: {
    scenes?: Array<{
      source_scene_number: number
      title: string
      resolved_scene_title: string
      continuation_of_source_scene_number: number | null
      summary: string
      narrative_goal: string
      conflict: string
      emotional_shift: string
      continuity_notes: string
      characters: string[]
      props: string[]
      special_terms: string[]
    }>
    knowledge?: Array<{ title: string; content: string; kind: string; tags: string[] }>
    entity_mapping_proposals?: Array<{
      entity_type: 'scene' | 'special_term'
      proposed_entity_label: string
      variants: string[]
      confidence: number
      rationale: string
    }>
    shots?: Array<{
      source_scene_number: number
      order: number
      task: string
      shot_size: string
      camera_position: string
      camera_movement: string
      duration_seconds: number
      description: string
      action_chain: string
      opening_state: string
      continuity_carrier: string
      dialogue_covered: string[]
      vfx_markers: string[]
    }>
    batches?: Array<{ source_scene_number: number; batch_index: number; shot_orders: number[]; estimated_seconds: number }>
    batch_prompts?: Array<{
      source_scene_number: number
      episode: number
      batch_index: number
      shot_orders: number[]
      estimated_seconds: number
      content: string
      metadata: { shot_count: number; dialogue_summary: string; characters: string; emotional_direction: string; scene: string }
    }>
    entries?: Array<{ file: string; name: string; description: string; fx_family: string; category: string; exclude: string }>
  }
  applied_at?: string
  applied_by?: string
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

export async function createScriptVersion(projectId: string): Promise<Workspace> {
  const response = await api.post(`/api/projects/${projectId}/script/versions`)
  return response.data.workspace
}

export interface ScriptVersionComparison {
  left: Workspace['script_revisions'][number] & { content: string }
  right: Workspace['script_revisions'][number] & { content: string }
  changes: Array<{ tag: 'replace' | 'delete' | 'insert'; left_start: number; left_end: number; right_start: number; right_end: number }>
  algorithm?: string
}

export async function compareScriptVersions(projectId: string, left: string, right: string): Promise<ScriptVersionComparison> {
  const response = await api.get(`/api/projects/${projectId}/script/versions/compare`, { params: { left, right } })
  return response.data
}

export async function activateScriptVersion(projectId: string, revisionId: string, rollbackDownstream: boolean): Promise<Workspace> {
  const response = await api.post(`/api/projects/${projectId}/script/versions/${revisionId}/activate`, { rollback_downstream: rollbackDownstream })
  return response.data.workspace
}

export async function analyzeScript(projectId: string, useAi = true, confirmLargeRepairs = false): Promise<Workspace> {
  const response = await api.post(`/api/projects/${projectId}/script/analyze`, { use_ai: useAi, confirm_large_repairs: confirmLargeRepairs })
  return response.data.workspace
}

export async function clearSceneAnalysis(projectId: string): Promise<Workspace> {
  const response = await api.delete(`/api/projects/${projectId}/script/analysis`)
  return response.data.workspace
}

export async function clearSceneSummaries(projectId: string): Promise<Workspace> {
  const response = await api.delete(`/api/projects/${projectId}/script/scene-summaries`)
  return response.data.workspace
}

export async function deleteAllScenes(projectId: string): Promise<Workspace> {
  const response = await api.delete(`/api/projects/${projectId}/script/scenes`)
  return response.data.workspace
}

export async function updateSceneAnalysis(projectId: string, sceneId: string, data: Partial<Workspace['scenes'][number]>): Promise<Workspace> {
  const response = await api.put(`/api/projects/${projectId}/scenes/${sceneId}/analysis`, data)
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

// ==================== VFX Reference Library ====================

export interface VfxReference {
  reference_id: string
  name: string
  description: string
  fx_family: string
  category: string
  exclude: string
  filename: string
  media_type: string
  size_bytes: number
  source: 'manual' | 'import'
  created_at: string
}

export function vfxReferenceFileUrl(projectId: string, referenceId: string): string {
  return `/api/projects/${projectId}/vfx-references/${referenceId}/file`
}

export async function listVfxReferences(projectId: string): Promise<VfxReference[]> {
  const response = await api.get(`/api/projects/${projectId}/vfx-references`)
  return response.data.references
}

export async function createVfxReference(
  projectId: string,
  file: File,
  name: string,
  description: string,
  fxFamily = '',
  category = 'custom'
): Promise<VfxReference> {
  const form = new FormData()
  form.append('file', file)
  form.append('name', name)
  form.append('description', description)
  form.append('fx_family', fxFamily)
  form.append('category', category)
  const response = await api.post(`/api/projects/${projectId}/vfx-references`, form)
  return response.data.reference
}

export async function deleteVfxReference(projectId: string, referenceId: string): Promise<void> {
  await api.delete(`/api/projects/${projectId}/vfx-references/${referenceId}`)
}

export async function importVfxLibrary(projectId: string, file: File): Promise<AgentRun> {
  const form = new FormData()
  form.append('file', file)
  const response = await api.post(`/api/projects/${projectId}/vfx-references/import`, form)
  return response.data.run
}

export async function generatePrompt(projectId: string, sceneId: string, shotId?: string, useAi = true): Promise<void> {
  await api.post(`/api/projects/${projectId}/prompts/generate`, { scene_id: sceneId, shot_id: shotId, use_ai: useAi })
}

export async function runScriptAnalysisAgent(projectId: string): Promise<AgentRun> {
  const response = await api.post(`/api/projects/${projectId}/agents/script-analysis`)
  return response.data.run
}

export async function runSceneAnalysisAgent(projectId: string, sceneNumbers: number[] = [], prompt = '', manualConversation = false): Promise<AgentRun> {
  const response = await api.post(`/api/projects/${projectId}/agents/scene-analysis`, { scene_numbers: sceneNumbers, prompt, manual_conversation: manualConversation })
  return response.data.run
}

export async function runScriptRevisionEditAgent(projectId: string, prompt: string): Promise<AgentRun> {
  const response = await api.post(`/api/projects/${projectId}/agents/script-revision-edit`, { prompt })
  return response.data.run
}

export async function runShotDesignAgent(projectId: string, sceneIds: string[] = []): Promise<AgentRun> {
  const response = await api.post(`/api/projects/${projectId}/agents/shot-design`, { scene_ids: sceneIds })
  return response.data.run
}

export async function runPromptGenerationAgent(projectId: string, sceneIds: string[] = []): Promise<AgentRun> {
  const response = await api.post(`/api/projects/${projectId}/agents/prompt-generation`, { scene_ids: sceneIds })
  return response.data.run
}

export async function sendAgentMessage(projectId: string, runId: string, prompt: string): Promise<AgentRun> {
  const response = await api.post(`/api/projects/${projectId}/agents/runs/${runId}/messages`, { prompt })
  return response.data.run
}

export async function getAgentRun(projectId: string, runId: string): Promise<AgentRun> {
  const response = await api.get(`/api/projects/${projectId}/agents/runs/${runId}`)
  return response.data.run
}

export async function applyAgentRun(projectId: string, runId: string, confirmLargeRepairs = false): Promise<{ workspace: Workspace; run: AgentRun }> {
  const response = await api.post(`/api/projects/${projectId}/agents/runs/${runId}/apply`, { confirm_large_repairs: confirmLargeRepairs })
  return response.data
}
