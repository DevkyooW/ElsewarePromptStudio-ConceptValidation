import { createContext, useContext, useEffect, useMemo, useState, useCallback } from 'react'

export type Theme = 'light' | 'dark' | 'system'
export type ResolvedTheme = 'light' | 'dark'

interface ThemeContextValue {
  /** User's preference: explicit (light/dark) or auto (system) */
  theme: Theme
  /** What is currently applied to the DOM (always 'light' or 'dark') */
  resolved: ResolvedTheme
  setTheme: (t: Theme) => void
  toggle: () => void
}

const STORAGE_KEY = 'elseware-theme'

function getSystemTheme(): ResolvedTheme {
  if (typeof window === 'undefined') return 'light'
  return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
}

function readStoredTheme(): Theme {
  if (typeof window === 'undefined') return 'system'
  const v = localStorage.getItem(STORAGE_KEY)
  if (v === 'light' || v === 'dark' || v === 'system') return v
  return 'system'
}

function applyThemeClass(resolved: ResolvedTheme) {
  const root = document.documentElement
  if (resolved === 'dark') root.classList.add('dark')
  else root.classList.remove('dark')
  // Sync with native form controls & scrollbar
  root.style.colorScheme = resolved
}

const ThemeContext = createContext<ThemeContextValue | null>(null)

export function ThemeProvider({ children }: { children: React.ReactNode }) {
  // Start with the stored preference, default 'system'
  const [theme, setThemeState] = useState<Theme>(() => readStoredTheme())
  // Resolved value starts from system so the first paint matches the OS
  const [resolved, setResolved] = useState<ResolvedTheme>(() => getSystemTheme())

  // Apply class on mount + whenever theme/resolved changes
  useEffect(() => {
    const next: ResolvedTheme = theme === 'system' ? getSystemTheme() : theme
    setResolved(next)
    applyThemeClass(next)
  }, [theme])

  // Listen to OS color-scheme changes when in 'system' mode
  useEffect(() => {
    if (theme !== 'system') return
    const mq = window.matchMedia('(prefers-color-scheme: dark)')
    const handler = () => {
      const next: ResolvedTheme = mq.matches ? 'dark' : 'light'
      setResolved(next)
      applyThemeClass(next)
    }
    mq.addEventListener('change', handler)
    return () => mq.removeEventListener('change', handler)
  }, [theme])

  const setTheme = useCallback((t: Theme) => {
    setThemeState(t)
    try {
      localStorage.setItem(STORAGE_KEY, t)
    } catch {
      // ignore quota / privacy errors
    }
  }, [])

  const toggle = useCallback(() => {
    // Toggle to the *opposite of currently resolved*; reset to explicit mode
    setTheme(resolved === 'dark' ? 'light' : 'dark')
  }, [resolved, setTheme])

  const value = useMemo(
    () => ({ theme, resolved, setTheme, toggle }),
    [theme, resolved, setTheme, toggle],
  )

  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>
}

export function useTheme(): ThemeContextValue {
  const ctx = useContext(ThemeContext)
  if (!ctx) {
    throw new Error('useTheme must be used within <ThemeProvider>')
  }
  return ctx
}

/**
 * Inline init script for index.html. Detects OS theme and sets
 * the .dark class *before* React paints, avoiding a flash.
 *
 * Import this string and inject it from main.tsx OR include as a
 * `<script>` in index.html. We export the function so it can be
 * called synchronously in main.tsx before createRoot.
 */
export function getThemeInitScript(): string {
  return `
(function() {
  try {
    var stored = localStorage.getItem('${STORAGE_KEY}');
    var mode = stored === 'light' || stored === 'dark' ? stored : 'system';
    var resolved = mode === 'system'
      ? (window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light')
      : mode;
    var root = document.documentElement;
    if (resolved === 'dark') root.classList.add('dark');
    else root.classList.remove('dark');
    root.style.colorScheme = resolved;
  } catch (e) {}
})();
`
}
