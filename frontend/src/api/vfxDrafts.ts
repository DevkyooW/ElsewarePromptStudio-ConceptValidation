import { api } from './client'
import type { AllModelEntry } from './imagegenHub'

export interface VfxDraftImage {
  image_id: string
  media_type: string
  size_bytes: number
  confirmed: boolean
  reference_id: string | null
  revised_prompt?: string
  created_at: string
}

export interface VfxDraft {
  draft_id: string
  title: string
  prompt: string
  negative_prompt: string
  reference_ids: string[]
  images_per_request: number
  auto_generate: boolean
  status: 'draft' | 'generating' | 'completed' | 'failed'
  error: string | null
  images: VfxDraftImage[]
  created_by: string
  created_at: string
  updated_at: string
  provider_id: string
  model_id: string
  size: string
  enable_web_search: boolean
  sequential_image_generation: boolean
}

export interface ImageGenStatus {
  source: 'imagegen-hub'
  configured: boolean
  models: AllModelEntry[]
}

export async function vfxDraftImagegenStatus(projectId: string): Promise<ImageGenStatus> {
  const response = await api.get(`/api/projects/${projectId}/vfx-drafts/status`)
  return response.data
}

export async function listVfxDrafts(projectId: string): Promise<VfxDraft[]> {
  const response = await api.get(`/api/projects/${projectId}/vfx-drafts`)
  return response.data.drafts
}

export async function createVfxDraft(
  projectId: string,
  data: {
    prompt: string
    title?: string
    negative_prompt?: string
    reference_ids?: string[]
    images_per_request?: number
    auto_generate?: boolean
    provider_id: string
    model_id: string
    size?: string
    enable_web_search?: boolean
    sequential_image_generation?: boolean
  }
): Promise<VfxDraft> {
  const response = await api.post(`/api/projects/${projectId}/vfx-drafts`, data)
  return response.data.draft
}

export async function updateVfxDraft(
  projectId: string,
  draftId: string,
  data: Partial<{
    prompt: string
    title: string
    negative_prompt: string
    reference_ids: string[]
    images_per_request: number
    auto_generate: boolean
    provider_id: string
    model_id: string
    size: string
    enable_web_search: boolean
    sequential_image_generation: boolean
  }>
): Promise<VfxDraft> {
  const response = await api.patch(`/api/projects/${projectId}/vfx-drafts/${draftId}`, data)
  return response.data.draft
}

export async function generateVfxDraft(projectId: string, draftId: string): Promise<VfxDraft> {
  const response = await api.post(`/api/projects/${projectId}/vfx-drafts/${draftId}/generate`)
  return response.data.draft
}

export async function confirmVfxDraftImage(
  projectId: string,
  draftId: string,
  imageId: string,
  data: { name: string; description?: string; fx_family?: string; category?: string }
): Promise<{ draft: VfxDraft; reference: { reference_id: string; name: string } }> {
  const response = await api.post(
    `/api/projects/${projectId}/vfx-drafts/${draftId}/images/${imageId}/confirm`,
    data
  )
  return response.data
}

export async function discardVfxDraftImage(
  projectId: string,
  draftId: string,
  imageId: string
): Promise<VfxDraft> {
  const response = await api.delete(`/api/projects/${projectId}/vfx-drafts/${draftId}/images/${imageId}`)
  return response.data.draft
}

export async function deleteVfxDraft(projectId: string, draftId: string): Promise<void> {
  await api.delete(`/api/projects/${projectId}/vfx-drafts/${draftId}`)
}

export function vfxDraftImageUrl(projectId: string, draftId: string, imageId: string): string {
  return `/api/projects/${projectId}/vfx-drafts/${draftId}/images/${imageId}/file`
}

/** Fetch an authenticated object URL for a draft image. */
export async function fetchDraftImageBlob(projectId: string, draftId: string, imageId: string): Promise<Blob> {
  const token = localStorage.getItem('token')
  const response = await fetch(vfxDraftImageUrl(projectId, draftId, imageId), {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  })
  if (!response.ok) throw new Error('fetch failed')
  return response.blob()
}
