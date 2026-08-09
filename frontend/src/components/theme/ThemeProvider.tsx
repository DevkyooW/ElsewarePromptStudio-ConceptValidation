import { createContext, useContext, useEffect, useMemo, useState, useCallback } from 'react'
import { updateMyPreferences, type AccountPreferences } from '@/api/auth'
import { useAuthStore } from '@/stores/authStore'
import { brandScaleFromAccent, pickReadableForeground } from '@/lib/color'

export type Theme = 'light' | 'dark' | 'system'
export type ResolvedTheme = 'light' | 'dark'
export type AccentColor = AccountPreferences['accent_color']

interface ThemeContextValue {
  /** User's preference: explicit (light/dark) or auto (system) */
  theme: Theme
  /** What is currently applied to the DOM (always 'light' or 'dark') */
  resolved: ResolvedTheme
  setTheme: (t: Theme) => void
  toggle: () => void
  accentColor: AccentColor
  customAccentHsl: string
  setAccentColor: (color: AccentColor, customHsl?: string) => void
}

const STORAGE_KEY = 'elseware-theme'
const ACCENT_STORAGE_KEY = 'elseware-accent'
const DEFAULT_ACCENT = '8 82% 52%'

const ACCENTS: Record<Exclude<AccentColor, 'custom'>, string> = {
  clay: DEFAULT_ACCENT,
  sage: '142 22% 42%',
  mist: '204 30% 48%',
  mauve: '326 24% 49%',
  ochre: '38 48% 46%',
}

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

function applyAccent(hsl: string) {
  const [hue = '8', saturation = '82%', lightness = '52%'] = hsl.split(/\s+/)
  const root = document.documentElement
  const dark = root.classList.contains('dark')
  const primary = `${hue} ${saturation} ${dark ? `${Math.min(78, Number(lightness.replace('%', '')) + 10)}%` : lightness}`
  root.style.setProperty('--primary', primary)
  root.style.setProperty('--ring', primary)
  root.style.setProperty('--accent', `${hue} ${Math.min(50, Number(saturation.replace('%', '')))}% ${dark ? '18%' : '96%'}`)
  root.style.setProperty('--accent-foreground', `${hue} ${saturation} ${dark ? '78%' : '30%'}`)
  // Contrast detection: pick a readable foreground for solid primary surfaces
  root.style.setProperty('--primary-foreground', pickReadableForeground([primary]))
  // Personalized brand ramp derived from the accent color
  const brand = brandScaleFromAccent(hsl)
  for (const [step, value] of Object.entries(brand)) {
    root.style.setProperty(`--brand-${step}`, value)
  }
  // Banner/title adaptive black-white text via contrast detection
  const stops = dark ? [brand['700'], brand['900']] : [brand['600'], brand['800']]
  root.style.setProperty('--banner-foreground', pickReadableForeground(stops))
}

const ThemeContext = createContext<ThemeContextValue | null>(null)

export function ThemeProvider({ children }: { children: React.ReactNode }) {
  const user = useAuthStore((state) => state.user)
  const setUser = useAuthStore((state) => state.setUser)
  // Start with the stored preference, default 'system'
  const [theme, setThemeState] = useState<Theme>(() => readStoredTheme())
  // Resolved value starts from system so the first paint matches the OS
  const [resolved, setResolved] = useState<ResolvedTheme>(() => getSystemTheme())
  const [accentColor, setAccentColorState] = useState<AccentColor>(() => (localStorage.getItem(ACCENT_STORAGE_KEY) as AccentColor) || 'clay')
  const [customAccentHsl, setCustomAccentHsl] = useState(DEFAULT_ACCENT)

  // Apply class on mount + whenever theme/resolved changes
  useEffect(() => {
    const next: ResolvedTheme = theme === 'system' ? getSystemTheme() : theme
    setResolved(next)
    applyThemeClass(next)
  }, [theme])

  useEffect(() => {
    const preferences = user?.preferences
    if (!preferences) return
    setThemeState(preferences.background_theme || 'system')
    setAccentColorState(preferences.accent_color || 'clay')
    setCustomAccentHsl(preferences.custom_accent_hsl || DEFAULT_ACCENT)
  }, [user?.preferences])

  useEffect(() => {
    const hsl = accentColor === 'custom' ? customAccentHsl : ACCENTS[accentColor]
    applyAccent(hsl || DEFAULT_ACCENT)
  }, [accentColor, customAccentHsl, resolved])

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
    if (user) {
      updateMyPreferences({ background_theme: t }).then(({ user: updated }) => setUser(updated)).catch(() => undefined)
    }
  }, [setUser, user])

  const setAccentColor = useCallback((color: AccentColor, customHsl?: string) => {
    const nextHsl = customHsl || customAccentHsl
    setAccentColorState(color)
    if (customHsl) setCustomAccentHsl(customHsl)
    try { localStorage.setItem(ACCENT_STORAGE_KEY, color) } catch { /* ignore storage errors */ }
    if (user) {
      updateMyPreferences({ accent_color: color, ...(customHsl ? { custom_accent_hsl: customHsl } : {}) }).then(({ user: updated }) => setUser(updated)).catch(() => undefined)
    }
    applyAccent(color === 'custom' ? nextHsl : ACCENTS[color])
  }, [customAccentHsl, setUser, user])

  const toggle = useCallback(() => {
    // Toggle to the *opposite of currently resolved*; reset to explicit mode
    setTheme(resolved === 'dark' ? 'light' : 'dark')
  }, [resolved, setTheme])

  const value = useMemo(
    () => ({ theme, resolved, setTheme, toggle, accentColor, customAccentHsl, setAccentColor }),
    [theme, resolved, setTheme, toggle, accentColor, customAccentHsl, setAccentColor],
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
