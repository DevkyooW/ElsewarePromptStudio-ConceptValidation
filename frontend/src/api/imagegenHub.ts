import { api } from './client'

export interface ProviderSummary {
  provider_id: string
  name: string
  protocol: string
  endpoint: string
  has_api_key: boolean
  models: string[]
  preset: string
  use_full_endpoint: boolean
  model_capabilities: Record<string, ModelCapabilities>
  access_control: ProviderAccess
  owner_id: string
  api_key?: string
}

export interface AccessGrant { user_ids: string[]; groups: string[] }
export interface ProviderAccess extends AccessGrant {
  server_wide: boolean
  models: Record<string, AccessGrant>
}

export interface ModelCapabilities {
  web_search: boolean
  sequential_image_generation: boolean
}

export interface AllModelEntry {
  display: string
  provider_id: string
  model_id: string
  protocol: string
  preset: string
  supports_web_search: boolean
  supports_sequential_images: boolean
}

export interface GeneratedImage {
  path: string
  filename: string
  media_type: string
  size_bytes: number
  revised_prompt: string
}

// ---- Providers ----

export async function listProviders(): Promise<ProviderSummary[]> {
  const response = await api.get('/api/imagegen-hub/providers')
  return response.data.providers
}

export async function createProvider(data: {
  name: string
  protocol: string
  endpoint: string
  api_key: string
  extra_headers?: Record<string, string>
  extra_params?: Record<string, unknown>
  preset?: string
  models: string[]
  use_full_endpoint?: boolean
  model_capabilities?: Record<string, ModelCapabilities>
  access_control?: ProviderAccess
}): Promise<{ provider_id: string; name: string }> {
  const response = await api.post('/api/imagegen-hub/providers', data)
  return response.data
}

export async function discoverModels(data: {
  protocol: string
  endpoint: string
  api_key: string
  preset?: string
  use_full_endpoint?: boolean
}): Promise<string[]> {
  const response = await api.post('/api/imagegen-hub/discover-models', data)
  return response.data.models
}

export async function testProviderModel(data: {
  protocol: string
  endpoint: string
  api_key: string
  preset?: string
  use_full_endpoint?: boolean
  model_id: string
}): Promise<{ connected: boolean; model_verified: boolean }> {
  const response = await api.post('/api/imagegen-hub/test-model', data)
  return response.data
}

export async function updateProvider(
  providerId: string,
  data: Partial<{
    name: string
    protocol: string
    endpoint: string
    api_key: string
    extra_headers: Record<string, string>
    extra_params: Record<string, unknown>
    preset: string
    use_full_endpoint: boolean
    models: string[]
    model_capabilities: Record<string, ModelCapabilities>
    access_control: ProviderAccess
  }>
): Promise<{ provider_id: string; name: string }> {
  const url = '/api/imagegen-hub/providers/' + providerId
  const response = await api.put(url, data)
  return response.data
}

export async function deleteProvider(providerId: string): Promise<void> {
  const url = '/api/imagegen-hub/providers/' + providerId
  await api.delete(url)
}

export async function getProvider(providerId: string): Promise<ProviderSummary> {
  const url = '/api/imagegen-hub/providers/' + providerId
  const response = await api.get(url)
  return response.data
}

// ---- Models ----

export async function addModel(providerId: string, modelId: string, capabilities?: ModelCapabilities): Promise<void> {
  const url = '/api/imagegen-hub/providers/' + providerId + '/models'
  await api.post(url, { model_id: modelId, capabilities })
}

export async function removeModel(providerId: string, modelId: string): Promise<void> {
  const url = '/api/imagegen-hub/providers/' + providerId + '/models/' + modelId
  await api.delete(url)
}

export async function fetchAvailableModels(providerId: string): Promise<string[]> {
  const url = '/api/imagegen-hub/providers/' + providerId + '/fetch-models'
  const response = await api.post(url)
  return response.data.models
}

export async function getAllConfiguredModels(): Promise<AllModelEntry[]> {
  const response = await api.get('/api/imagegen-hub/all-models')
  return response.data.models
}

// ---- Image Generation ----

export interface ImageTaskSubmission { task_id: string; status: 'queued'; message: string }
export interface MultiImageTaskSubmission extends ImageTaskSubmission { child_task_ids: string[] }

export async function generateImages(data: {
  provider_id: string
  model_id: string
  prompt: string
  negative_prompt?: string
  size?: string
  n?: number
  enable_web_search?: boolean
  sequential_image_generation?: boolean
}): Promise<ImageTaskSubmission> {
  const response = await api.post('/api/imagegen-hub/generate', data, {
    timeout: 600000,
  })
  return response.data
}

export async function generateWithReferences(
  providerId: string,
  modelId: string,
  prompt: string,
  negativePrompt: string,
  size: string,
  n: number,
  files: File[],
  enableWebSearch = false,
  sequentialImageGeneration = false
): Promise<ImageTaskSubmission> {
  const formData = new FormData()
  formData.append('provider_id', providerId)
  formData.append('model_id', modelId)
  formData.append('prompt', prompt)
  formData.append('negative_prompt', negativePrompt)
  formData.append('size', size)
  formData.append('n', String(n))
  formData.append('enable_web_search', String(enableWebSearch))
  formData.append('sequential_image_generation', String(sequentialImageGeneration))
  for (const file of files) {
    formData.append('files', file)
  }
  const url = '/api/imagegen-hub/generate-with-references'
  const response = await api.post(url, formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    timeout: 600000,
  })
  return response.data
}

export async function generateMultiImages(data: {
  models: Array<{ provider_id: string; model_id: string; enable_web_search?: boolean; sequential_image_generation?: boolean }>; prompt: string; negative_prompt?: string; size?: string; n?: number
}): Promise<MultiImageTaskSubmission> {
  const response = await api.post('/api/imagegen-hub/generate-multi', data)
  return response.data
}

export async function generateMultiWithReferences(
  models: Array<{ provider_id: string; model_id: string; enable_web_search?: boolean; sequential_image_generation?: boolean }>, prompt: string, negativePrompt: string, size: string, n: number, files: File[]
): Promise<MultiImageTaskSubmission> {
  const formData = new FormData()
  formData.append('models', JSON.stringify(models))
  formData.append('prompt', prompt); formData.append('negative_prompt', negativePrompt); formData.append('size', size); formData.append('n', String(n))
  files.forEach((file) => formData.append('files', file))
  const response = await api.post('/api/imagegen-hub/generate-multi-with-references', formData)
  return response.data
}

export function generatedImageUrl(filename: string): string {
  return '/api/imagegen-hub/images/' + filename
}

export async function fetchGeneratedImageBlob(filename: string): Promise<Blob> {
  const token = localStorage.getItem('token')
  const url = generatedImageUrl(filename)
  const response = await fetch(url, {
    headers: token ? { Authorization: 'Bearer ' + token } : {},
  })
  if (!response.ok) throw new Error('fetch failed')
  return response.blob()
}
