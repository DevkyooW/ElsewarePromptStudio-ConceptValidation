import { api } from './client'

export interface ConfigSection {
  [key: string]: unknown
}

export interface ConfigFile {
  name: string
  path: string
  type: 'global' | 'module'
  size: number
  modified: string
}

export interface ConfigResponse {
  sections: Record<string, ConfigSection>
  files: ConfigFile[]
}

export interface ConfigSchema {
  [key: string]: unknown
}

export interface ValidationResult {
  valid: boolean
  errors: string[]
}

export interface ConflictInfo {
  section: string
  file_path: string
  detected_at: string
}

export interface ModelConnectionTestResult {
  connected: boolean
  models_verified: boolean
  status_code?: number
  latency_ms?: number
  endpoint: string
  use_full_endpoint?: boolean
  message: string
  can_prompt_test?: boolean
  models?: Array<{ tier: string; model: string; available: boolean }>
}

export interface ModelPromptTestResult {
  responded: boolean
  status_code?: number
  latency_ms?: number
  endpoint: string
  use_full_endpoint?: boolean
  preview?: string
  message: string
}

export interface ModelListResult {
  success: boolean
  models: string[]
  endpoint: string
  use_full_endpoint?: boolean
  status_code?: number
  latency_ms?: number
  message?: string
}

// Get all config
export async function getAllConfig(): Promise<ConfigResponse> {
  const response = await api.get('/api/config/')
  return response.data
}

// Get single section
export async function getSection(section: string, module?: string): Promise<ConfigSection> {
  const params = module ? { module } : {}
  const response = await api.get(`/api/config/${section}`, { params })
  return response.data.data
}

// Save section
export async function saveSection(
  section: string,
  data: ConfigSection,
  module?: string
): Promise<void> {
  const params = module ? { module } : {}
  await api.put(`/api/config/${section}`, { data, validate: true }, { params })
}

// Get JSON schema for section
export async function getSectionSchema(section: string, module?: string): Promise<ConfigSchema> {
  const params = module ? { module } : {}
  const response = await api.get(`/api/config/${section}/schema`, { params })
  return response.data.schema
}

// Validate config
export async function validateConfig(
  section: string,
  data: ConfigSection,
  module?: string
): Promise<ValidationResult> {
  const response = await api.post('/api/config/validate', { section, data, module })
  return response.data
}

// List all files
export async function listConfigFiles(): Promise<ConfigFile[]> {
  const response = await api.get('/api/config/files')
  return response.data.files
}

// Get config guide
export async function getConfigGuide(): Promise<string> {
  const response = await api.get('/api/config/guide')
  return response.data.content
}

// Get schemas list
export async function getSchemasList(): Promise<{
  global_schemas: string[]
  module_schemas: string[]
}> {
  const response = await api.get('/api/config/schemas/list')
  return response.data
}

// Detect conflicts
export async function getConflicts(): Promise<ConflictInfo[]> {
  const response = await api.get('/api/config/conflicts')
  return response.data.conflicts
}

// Resolve conflict
export async function resolveConflict(section: string, useFile: boolean): Promise<void> {
  await api.post('/api/config/conflicts/resolve', { section, use_file: useFile })
}

export async function testModelConnection(data: {
  mode: '9router' | 'custom'
  protocol: 'openai' | 'openai-chat' | 'openai-responses' | 'anthropic' | 'gemini'
  endpoint: string
  use_full_endpoint?: boolean
  api_key: string
  models: Record<string, string>
}): Promise<ModelConnectionTestResult> {
  const response = await api.post('/api/config/ai/test-connection', data)
  return response.data
}

export async function testModelPrompt(data: {
  mode: '9router' | 'custom'
  protocol: 'openai' | 'openai-chat' | 'openai-responses' | 'anthropic' | 'gemini'
  endpoint: string
  use_full_endpoint?: boolean
  api_key: string
  models: Record<string, string>
  model: string
}): Promise<ModelPromptTestResult> {
  const response = await api.post('/api/config/ai/test-prompt', data)
  return response.data
}

export async function listModelOptions(data: {
  mode: '9router' | 'custom'
  protocol: 'openai' | 'openai-chat' | 'openai-responses' | 'anthropic' | 'gemini'
  endpoint: string
  use_full_endpoint?: boolean
  api_key: string
  models: Record<string, string>
}): Promise<ModelListResult> {
  const response = await api.post('/api/config/ai/models', data)
  return response.data
}
