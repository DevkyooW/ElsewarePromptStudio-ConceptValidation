import { api } from './client'

export interface Annotation {
  annotation_id: string
  project_id: string
  episode: number
  batch_id: string
  batch_index: number
  original_prompt: string
  generation_count: number
  generated_at: string
  model_used: string
  has_manual_edit: boolean
  manual_prompt: string | null
  annotated_at: string | null
  annotation_notes: string | null
  comparison_status: 'pending' | 'comparing' | 'completed' | 'failed'
  comparison_result: ComparisonResult | null
  quality_score: number | null
  quality_reason: string | null
  scored_at: string | null
}

export interface ComparisonResult {
  comparison_id: string
  annotation_id: string
  compared_at: string
  model_used: string
  dimensions: ComparisonDimension[]
  overall_summary: string
  improvement_suggestions: string[]
  quality_score: number | null
  quality_reason: string | null
}

export interface ComparisonDimension {
  dimension: string
  dimension_label: string
  summary: string
  original_detail: string
  modified_detail: string
  improvement_direction: string
}

export interface QualityStatistics {
  total_samples: number
  average_score: number
  score_distribution: Record<string, number>
  common_improvements: string[]
  scoring_criteria: string
}

export interface TaskStats {
  running: boolean
  queue_size: number
  max_concurrent: number
  total_queued: number
  total_completed: number
  total_failed: number
}

// Create annotation
export async function createAnnotation(data: {
  project_id: string
  episode: number
  batch_id: string
  batch_index: number
  original_prompt: string
  generation_count?: number
  model_used?: string
  annotation_notes?: string
}): Promise<Annotation> {
  const response = await api.post('/api/annotations/', data)
  return response.data.annotation
}

// Get annotation
export async function getAnnotation(
  projectId: string,
  batchId: string
): Promise<Annotation> {
  const response = await api.get(`/api/annotations/${projectId}/${batchId}`)
  return response.data.annotation
}

// Get annotation by ID
export async function getAnnotationById(
  projectId: string,
  annotationId: string
): Promise<Annotation> {
  const response = await api.get(
    `/api/annotations/${projectId}/by-id/${annotationId}`
  )
  return response.data.annotation
}

// Update annotation
export async function updateAnnotation(
  projectId: string,
  annotationId: string,
  data: {
    manual_prompt?: string
    annotation_notes?: string
    generation_count?: number
    quality_score?: number
    quality_reason?: string
  }
): Promise<Annotation> {
  const response = await api.put(
    `/api/annotations/${projectId}/${annotationId}`,
    data
  )
  return response.data.annotation
}

// Delete annotation
export async function deleteAnnotation(
  projectId: string,
  annotationId: string
): Promise<void> {
  await api.delete(`/api/annotations/${projectId}/${annotationId}`)
}

// List annotations
export async function listAnnotations(
  projectId: string,
  filters?: {
    episode?: number
    only_with_edits?: boolean
    only_with_comparisons?: boolean
  }
): Promise<{ annotations: Annotation[]; total: number }> {
  const response = await api.get(`/api/annotations/list/${projectId}`, {
    params: filters,
  })
  return response.data
}

// Trigger comparison
export async function triggerComparison(
  annotationId: string,
  force: boolean = false
): Promise<void> {
  await api.post('/api/annotations/compare', {
    annotation_id: annotationId,
    force,
  })
}

// Get comparison result
export async function getComparisonResult(
  projectId: string,
  annotationId: string
): Promise<{
  status: string
  comparison?: ComparisonResult
  message?: string
}> {
  const response = await api.get(
    `/api/annotations/${projectId}/${annotationId}/comparison`
  )
  return response.data
}

// Get quality statistics
export async function getQualityStatistics(
  projectId: string
): Promise<QualityStatistics> {
  const response = await api.get(`/api/annotations/statistics/${projectId}`)
  return response.data.statistics
}

// Get task stats
export async function getTaskStats(): Promise<TaskStats> {
  const response = await api.get('/api/annotations/task-stats')
  return response.data.stats
}

// Export annotations
export async function exportAnnotations(data: {
  range_type: 'batch' | 'episode' | 'project' | 'custom'
  format: 'json' | 'jsonl' | 'markdown'
  project_ids?: string[]
  episodes?: number[]
  batch_ids?: string[]
  custom_annotation_ids?: string[]
  include_original?: boolean
  include_modified?: boolean
  include_comparison?: boolean
  include_statistics?: boolean
}): Promise<{
  export_id: string
  format: string
  total_samples: number
  filename: string
  data: string
}> {
  const response = await api.post('/api/annotations/export', data)
  return response.data
}

// Export and save
export async function exportAndSave(data: {
  range_type: 'batch' | 'episode' | 'project' | 'custom'
  format: 'json' | 'jsonl' | 'markdown'
  project_ids?: string[]
  episodes?: number[]
  batch_ids?: string[]
  custom_annotation_ids?: string[]
}): Promise<{
  export_id: string
  filepath: string
  total_samples: number
  size_bytes: number
}> {
  const response = await api.post('/api/annotations/export/save', data)
  return response.data
}
