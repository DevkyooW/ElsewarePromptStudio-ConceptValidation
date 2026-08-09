import { api } from './client'

export interface ProviderSummary {
  provider_id: string
  name: string
  protocol: string
  endpoint: string
  has_api_key: boolean
  models: string[]
  preset: string
}

export interface AllModelEntry {
  display: string
  provider_id: string
  model_id: string
  protocol: string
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
}): Promise<{ provider_id: string; name: string }> {
  const response = await api.post('/api/imagegen-hub/providers', data)
  return response.data
}

export async function discoverModels(data: {
  protocol: string
  endpoint: string
  api_key: string
  preset?: string
}): Promise<string[]> {
  const response = await api.post('/api/imagegen-hub/discover-models', data)
  return response.data.models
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

export async function addModel(providerId: string, modelId: string): Promise<void> {
  const url = '/api/imagegen-hub/providers/' + providerId + '/models'
  await api.post(url, { model_id: modelId })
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

export async function generateImages(data: {
  provider_id: string
  model_id: string
  prompt: string
  negative_prompt?: string
  size?: string
  n?: number
}): Promise<GeneratedImage[]> {
  const response = await api.post('/api/imagegen-hub/generate', data)
  return response.data.images
}

export async function generateWithReferences(
  providerId: string,
  modelId: string,
  prompt: string,
  negativePrompt: string,
  size: string,
  n: number,
  files: File[]
): Promise<GeneratedImage[]> {
  const formData = new FormData()
  formData.append('provider_id', providerId)
  formData.append('model_id', modelId)
  formData.append('prompt', prompt)
  formData.append('negative_prompt', negativePrompt)
  formData.append('size', size)
  formData.append('n', String(n))
  for (const file of files) {
    formData.append('files', file)
  }
  const url = '/api/imagegen-hub/generate-with-references'
  const response = await api.post(url, formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    timeout: 300000,
  })
  return response.data.images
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
