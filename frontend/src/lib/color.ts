/**
 * Color math for personalized theme contrast detection.
 *
 * The app stores colors as space-separated HSL triples ("H S% L%", matching
 * how CSS custom properties are consumed via `hsl(var(--x))`). These helpers
 * parse that format, compute WCAG relative luminance and contrast ratios, and
 * pick readable foreground colors — used to keep banner/title text and text on
 * solid primary surfaces readable for any user-picked accent color.
 */

export interface Hsl {
  h: number
  s: number
  l: number
}

export interface Rgb {
  r: number
  g: number
  b: number
}

const FALLBACK_ACCENT = '8 82% 52%'

/**
 * Parses an "H S% L%" triple (whitespace- or comma-separated, with an optional
 * `hsl(...)` wrapper). Returns null when the input is not a valid triple.
 */
export function parseHsl(input: string): Hsl | null {
  const cleaned = input.trim().replace(/^hsl\s*\(/i, '').replace(/\)$/, '').trim()
  const parts = cleaned.split(/[\s,]+/).filter(Boolean)
  if (parts.length < 3) return null
  const h = Number.parseFloat(parts[0])
  const s = Number.parseFloat(parts[1])
  const l = Number.parseFloat(parts[2])
  if ([h, s, l].some((v) => Number.isNaN(v))) return null
  return {
    h: ((h % 360) + 360) % 360,
    s: Math.min(100, Math.max(0, s)),
    l: Math.min(100, Math.max(0, l)),
  }
}

/** Converts HSL (s/l in 0..100) to 0..255 RGB. */
export function hslToRgb({ h, s, l }: Hsl): Rgb {
  const sn = s / 100
  const ln = l / 100
  const c = (1 - Math.abs(2 * ln - 1)) * sn
  const hp = h / 60
  const x = c * (1 - Math.abs((hp % 2) - 1))
  let r = 0
  let g = 0
  let b = 0
  if (hp < 1) [r, g, b] = [c, x, 0]
  else if (hp < 2) [r, g, b] = [x, c, 0]
  else if (hp < 3) [r, g, b] = [0, c, x]
  else if (hp < 4) [r, g, b] = [0, x, c]
  else if (hp < 5) [r, g, b] = [x, 0, c]
  else [r, g, b] = [c, 0, x]
  const m = ln - c / 2
  return {
    r: Math.round((r + m) * 255),
    g: Math.round((g + m) * 255),
    b: Math.round((b + m) * 255),
  }
}

/** WCAG 2.x relative luminance (0..1). */
export function relativeLuminance({ r, g, b }: Rgb): number {
  const channel = (v: number) => {
    const c = v / 255
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4
  }
  return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)
}

/** WCAG contrast ratio (1..21) between two luminance values. */
export function contrastRatio(l1: number, l2: number): number {
  const hi = Math.max(l1, l2)
  const lo = Math.min(l1, l2)
  return (hi + 0.05) / (lo + 0.05)
}

/**
 * Picks a readable foreground for one or more background colors (multiple
 * colors — e.g. gradient stops — are averaged in RGB space), choosing between
 * a near-white and a near-black candidate so results match the existing
 * design tokens.
 *
 * The design language defaults to white text on colored surfaces, so white is
 * kept unless it fails WCAG AA (< 4.5:1) AND the dark candidate both passes
 * AA and beats white by a meaningful margin (1.25x) — this preserves white on
 * mid-dark accents like the default clay crimson (where black technically
 * scores a hair higher, 4.5 vs 4.1) while flipping to dark text on pale
 * accents where white would be unreadable. Falls back to white for invalid
 * input.
 */
export function pickReadableForeground(
  backgrounds: string[],
  candidates: { light?: string; dark?: string } = {},
): string {
  const light = candidates.light ?? '0 0% 100%'
  const dark = candidates.dark ?? '220 25% 8%'
  const rgbs = backgrounds
    .map(parseHsl)
    .filter((v): v is Hsl => v !== null)
    .map(hslToRgb)
  if (rgbs.length === 0) return light
  const avg: Rgb = {
    r: rgbs.reduce((sum, c) => sum + c.r, 0) / rgbs.length,
    g: rgbs.reduce((sum, c) => sum + c.g, 0) / rgbs.length,
    b: rgbs.reduce((sum, c) => sum + c.b, 0) / rgbs.length,
  }
  const bgLum = relativeLuminance(avg)
  const lightParsed = parseHsl(light)
  const darkParsed = parseHsl(dark)
  const lightLum = lightParsed ? relativeLuminance(hslToRgb(lightParsed)) : 1
  const darkLum = darkParsed ? relativeLuminance(hslToRgb(darkParsed)) : 0
  const lightContrast = contrastRatio(bgLum, lightLum)
  const darkContrast = contrastRatio(bgLum, darkLum)
  if (lightContrast < 4.5 && darkContrast >= 4.5 && darkContrast > lightContrast * 1.25) return dark
  return light
}

export type BrandStep =
  | '50'
  | '100'
  | '200'
  | '300'
  | '400'
  | '500'
  | '600'
  | '700'
  | '800'
  | '900'

/** The hand-tuned ramp from index.css; returned verbatim for the default accent. */
const BUILTIN_RAMP: Record<BrandStep, string> = {
  '50': '0 100% 97%',
  '100': '0 100% 94%',
  '200': '0 95% 88%',
  '300': '0 90% 78%',
  '400': '5 88% 64%',
  '500': '8 82% 52%',
  '600': '8 78% 44%',
  '700': '8 70% 36%',
  '800': '8 65% 28%',
  '900': '8 60% 20%',
}

/**
 * Blend factor of each ramp step relative to the accent color. Steps 50-400
 * blend toward near-white (98% lightness / 100% saturation); steps 600-900
 * blend toward near-black (6% lightness / 50% saturation). For the default
 * accent `8 82% 52%` the hand-tuned built-in ramp is returned verbatim, so
 * the default look is pixel-identical; other accents get the blended ramp
 * (within ~2% saturation of the same curve).
 */
const RAMP_FACTORS: Record<BrandStep, number> = {
  '50': 0.98,
  '100': 0.91,
  '200': 0.78,
  '300': 0.57,
  '400': 0.26,
  '500': 0,
  '600': 0.17,
  '700': 0.35,
  '800': 0.52,
  '900': 0.7,
}

/**
 * Derives the full `--brand-50..900` ramp from the user's accent color so the
 * hero banner gradient (and other brand surfaces) follow the personalized
 * theme color. Returns "H S% L%" strings keyed by step.
 */
export function brandScaleFromAccent(hsl: string): Record<BrandStep, string> {
  const accent = parseHsl(hsl) ?? parseHsl(FALLBACK_ACCENT)!
  if (accent.h === 8 && accent.s === 82 && accent.l === 52) return { ...BUILTIN_RAMP }
  const scale = {} as Record<BrandStep, string>
  for (const step of Object.keys(RAMP_FACTORS) as BrandStep[]) {
    const f = RAMP_FACTORS[step]
    const towardLight = Number(step) <= 500
    const l = towardLight ? accent.l + (98 - accent.l) * f : accent.l + (6 - accent.l) * f
    const s = towardLight ? accent.s + (100 - accent.s) * f : accent.s + (50 - accent.s) * f
    scale[step] = `${Math.round(accent.h)} ${Math.round(s)}% ${Math.round(l)}%`
  }
  return scale
}
