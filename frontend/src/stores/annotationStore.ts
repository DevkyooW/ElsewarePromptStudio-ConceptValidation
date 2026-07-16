import { create } from 'zustand'
import type { Annotation, QualityStatistics } from '@/api/annotations'

interface AnnotationState {
  annotations: Annotation[]
  selectedAnnotation: Annotation | null
  statistics: QualityStatistics | null
  filters: {
    episode: number | null
    onlyWithEdits: boolean
    onlyWithComparisons: boolean
  }
  isLoading: boolean
  error: string | null
  setAnnotations: (annotations: Annotation[]) => void
  setSelectedAnnotation: (annotation: Annotation | null) => void
  setStatistics: (stats: QualityStatistics | null) => void
  setFilters: (filters: Partial<AnnotationState['filters']>) => void
  setLoading: (v: boolean) => void
  setError: (e: string | null) => void
}

export const useAnnotationStore = create<AnnotationState>((set) => ({
  annotations: [],
  selectedAnnotation: null,
  statistics: null,
  filters: {
    episode: null,
    onlyWithEdits: false,
    onlyWithComparisons: false,
  },
  isLoading: false,
  error: null,
  setAnnotations: (annotations) => set({ annotations }),
  setSelectedAnnotation: (annotation) => set({ selectedAnnotation: annotation }),
  setStatistics: (stats) => set({ statistics: stats }),
  setFilters: (filters) =>
    set((s) => ({ filters: { ...s.filters, ...filters } })),
  setLoading: (v) => set({ isLoading: v }),
  setError: (e) => set({ error: e }),
}))
