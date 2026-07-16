import { create } from 'zustand'
import type { User } from '@/api/auth'

interface AuthState {
  user: User | null
  token: string | null
  isAuthenticated: boolean
  setSession: (token: string, user: User) => void
  setUser: (user: User | null) => void
  logout: () => void
}

const initialToken = localStorage.getItem('token')

export const useAuthStore = create<AuthState>((set) => ({
  user: null,
  token: initialToken,
  isAuthenticated: Boolean(initialToken),
  setSession: (token, user) => {
    localStorage.setItem('token', token)
    set({ token, user, isAuthenticated: true })
  },
  setUser: (user) => set({ user, isAuthenticated: Boolean(user || localStorage.getItem('token')) }),
  logout: () => {
    localStorage.removeItem('token')
    set({ token: null, user: null, isAuthenticated: false })
  },
}))
