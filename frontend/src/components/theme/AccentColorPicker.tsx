import { useState } from 'react'
import { Palette, SlidersHorizontal } from 'lucide-react'
import { cn } from '@/lib/utils'
import { useLanguage } from '@/i18n/LanguageProvider'
import { useTheme, type AccentColor } from './ThemeProvider'

const PRESETS: Array<{ id: Exclude<AccentColor, 'custom'>; label: string; hsl: string }> = [
  { id: 'clay', label: 'Clay', hsl: '8 82% 52%' },
  { id: 'sage', label: 'Sage', hsl: '142 22% 42%' },
  { id: 'mist', label: 'Mist', hsl: '204 30% 48%' },
  { id: 'mauve', label: 'Mauve', hsl: '326 24% 49%' },
  { id: 'ochre', label: 'Ochre', hsl: '38 48% 46%' },
]

export function AccentColorPicker() {
  const { t } = useLanguage()
  const { accentColor, customAccentHsl, setAccentColor } = useTheme()
  const [open, setOpen] = useState(false)
  const [advanced, setAdvanced] = useState(false)
  const [hue, saturation, lightness] = customAccentHsl.replace(/%/g, '').split(/\s+/).map(Number)
  const setHslPart = (index: number, value: number) => {
    const parts = [hue || 8, saturation || 82, lightness || 52]
    parts[index] = value
    setAccentColor('custom', `${parts[0]} ${parts[1]}% ${parts[2]}%`)
  }
  return <div className="relative"><button aria-label={t('Accent color')} title={t('Accent color')} onClick={() => setOpen((value) => !value)} className="btn-press inline-flex h-9 w-9 items-center justify-center rounded-full border bg-card/60 text-muted-foreground shadow-sm backdrop-blur hover:bg-card hover:text-foreground"><Palette className="h-4 w-4" /><span className="absolute bottom-1 h-1.5 w-3 rounded-full" style={{ backgroundColor: `hsl(${accentColor === 'custom' ? customAccentHsl : PRESETS.find((item) => item.id === accentColor)?.hsl || PRESETS[0].hsl})` }} /></button>{open && <div className="absolute right-0 top-11 z-50 w-72 border bg-popover p-3 shadow-xl"><div className="flex items-center justify-between"><p className="text-sm font-semibold">{t('Accent color')}</p><button className="text-xs text-muted-foreground hover:text-foreground" onClick={() => setAdvanced((value) => !value)}><SlidersHorizontal className="mr-1 inline h-3.5 w-3.5" />{t('Advanced')}</button></div><div className="mt-3 grid grid-cols-5 gap-2">{PRESETS.map((preset) => <button key={preset.id} title={t(preset.label)} onClick={() => setAccentColor(preset.id)} className={cn('h-9 w-9 rounded-full border-2 transition-transform hover:scale-105', accentColor === preset.id ? 'border-foreground' : 'border-transparent')} style={{ backgroundColor: `hsl(${preset.hsl})` }} />)}</div>{advanced && <div className="mt-4 border-t pt-3"><div className="mb-3 h-20 rounded-full border" style={{ background: 'conic-gradient(hsl(0 80% 52%), hsl(60 80% 52%), hsl(120 80% 42%), hsl(180 80% 42%), hsl(240 80% 52%), hsl(300 80% 52%), hsl(360 80% 52%))' }} /><HslControl label="H" value={hue || 8} min={0} max={360} onChange={(value) => setHslPart(0, value)} /><HslControl label="S" value={saturation || 82} min={0} max={100} onChange={(value) => setHslPart(1, value)} /><HslControl label="L" value={lightness || 52} min={0} max={100} onChange={(value) => setHslPart(2, value)} /></div>}</div>}</div>
}

function HslControl({ label, value, min, max, onChange }: { label: string; value: number; min: number; max: number; onChange: (value: number) => void }) { return <label className="mt-2 flex items-center gap-2 text-xs"><span className="w-3 font-semibold">{label}</span><input className="w-full accent-primary" type="range" min={min} max={max} value={value} onChange={(event) => onChange(Number(event.target.value))} /><span className="w-8 text-right text-muted-foreground">{value}</span></label> }
