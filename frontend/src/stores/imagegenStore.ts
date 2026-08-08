import { create } from 'zustand'
import type { AllModelEntry, GeneratedImage, ProviderSummary } from '@/api/imagegenHub'

export type GenMode = 'text2img' | 'img2img'

interface ImageGenState {
  // Config view
  providers: ProviderSummary[]
  setProviders: (p: ProviderSummary[]) => void

  // Generation view
  mode: GenMode
  setMode: (m: GenMode) => void
  selectedModel: AllModelEntry | null
  setSelectedModel: (m: AllModelEntry | null) => void
  prompt: string
  setPrompt: (p: string) => void
  negativePrompt: string
  setNegativePrompt: (p: string) => void
  referenceFiles: File[]
  setReferenceFiles: (f: File[]) => void
  addReferenceFile: (f: File) => void
  removeReferenceFile: (index: number) => void
  imageSize: string
  setImageSize: (s: string) => void
  imageCount: number
  setImageCount: (n: number) => void
  isGenerating: boolean
  setIsGenerating: (v: boolean) => void
  generatedImages: GeneratedImage[]
  setGeneratedImages: (images: GeneratedImage[]) => void
  appendGeneratedImages: (images: GeneratedImage[]) => void
  error: string | null
  setError: (e: string | null) => void

  // All configured models for selection
  allModels: AllModelEntry[]
  setAllModels: (m: AllModelEntry[]) => void

  // Config panel sub-view
  configView: 'list' | 'add' | 'edit' | 'models'
  setConfigView: (v: 'list' | 'add' | 'edit' | 'models') => void
  editingProvider: ProviderSummary | null
  setEditingProvider: (p: ProviderSummary | null) => void
}

export const useImageGenStore = create<ImageGenState>((set) => ({
  providers: [],
  setProviders: (p) => set({ providers: p }),

  mode: 'text2img',
  setMode: (m) => set({ mode: m }),
  selectedModel: null,
  setSelectedModel: (m) => set({ selectedModel: m }),
  prompt: '',
  setPrompt: (p) => set({ prompt: p }),
  negativePrompt: '',
  setNegativePrompt: (p) => set({ negativePrompt: p }),
  referenceFiles: [],
  setReferenceFiles: (f) => set({ referenceFiles: f }),
  addReferenceFile: (f) => set((s) => ({ referenceFiles: [...s.referenceFiles, f].slice(0, 10) })),
  removeReferenceFile: (index) => set((s) => ({ referenceFiles: s.referenceFiles.filter((_, i) => i !== index) })),
  imageSize: '1024x1024',
  setImageSize: (s) => set({ imageSize: s }),
  imageCount: 1,
  setImageCount: (n) => set({ imageCount: n }),
  isGenerating: false,
  setIsGenerating: (v) => set({ isGenerating: v }),
  generatedImages: [],
  setGeneratedImages: (images) => set({ generatedImages: images }),
  appendGeneratedImages: (images) => set((s) => ({ generatedImages: [...images, ...s.generatedImages] })),
  error: null,
  setError: (e) => set({ error: e }),

  allModels: [],
  setAllModels: (m) => set({ allModels: m }),

  configView: 'list',
  setConfigView: (v) => set({ configView: v }),
  editingProvider: null,
  setEditingProvider: (p) => set({ editingProvider: p }),
}))
