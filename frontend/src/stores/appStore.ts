import { create } from 'zustand'

interface AppState {
  isOnboarded: boolean
  setOnboarded: (v: boolean) => void
  sidebarOpen: boolean
  toggleSidebar: () => void
  currentProject: string | null
  setCurrentProject: (id: string | null) => void
  isLoading: boolean
  setLoading: (v: boolean) => void
}

export const useAppStore = create<AppState>((set) => ({
  isOnboarded: false,
  setOnboarded: (v) => set({ isOnboarded: v }),
  sidebarOpen: true,
  toggleSidebar: () => set((s) => ({ sidebarOpen: !s.sidebarOpen })),
  currentProject: null,
  setCurrentProject: (id) => set({ currentProject: id }),
  isLoading: false,
  setLoading: (v) => set({ isLoading: v }),
}))
