import { create } from 'zustand'
import type { ConfigSection, ConfigFile } from '@/api/config'

interface ConfigState {
  sections: Record<string, ConfigSection>
  files: ConfigFile[]
  activeSection: string | null
  activeModule: boolean
  isLoading: boolean
  error: string | null
  conflicts: Array<{ section: string; file_path: string }>
  setSections: (sections: Record<string, ConfigSection>) => void
  setFiles: (files: ConfigFile[]) => void
  setActiveSection: (section: string | null, isModule?: boolean) => void
  setLoading: (v: boolean) => void
  setError: (e: string | null) => void
  setConflicts: (conflicts: Array<{ section: string; file_path: string }>) => void
}

export const useConfigStore = create<ConfigState>((set) => ({
  sections: {},
  files: [],
  activeSection: null,
  activeModule: false,
  isLoading: false,
  error: null,
  conflicts: [],
  setSections: (sections) => set({ sections }),
  setFiles: (files) => set({ files }),
  setActiveSection: (section, isModule = false) =>
    set({ activeSection: section, activeModule: isModule }),
  setLoading: (v) => set({ isLoading: v }),
  setError: (e) => set({ error: e }),
  setConflicts: (conflicts) => set({ conflicts }),
}))
