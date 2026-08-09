import { useEffect, useMemo, useRef, useState } from 'react'
import { Check, ChevronDown, Search, X } from 'lucide-react'
import type { AllModelEntry } from '@/api/imagegenHub'
import { useLanguage } from '@/i18n/LanguageProvider'

interface Props {
  models: AllModelEntry[]
  value: AllModelEntry | null
  onChange: (model: AllModelEntry | null) => void
  className?: string
  userId?: string
  multiple?: boolean
  values?: AllModelEntry[]
  onMultipleChange?: (models: AllModelEntry[]) => void
}

function modelKey(model: AllModelEntry) {
  return `${model.provider_id}/${model.model_id}`
}

function providerName(model: AllModelEntry) {
  const suffix = `/${model.model_id}`
  return model.display.endsWith(suffix) ? model.display.slice(0, -suffix.length) : model.provider_id
}

export function ImageModelPicker({ models, value, onChange, className = '', userId, multiple = false, values = [], onMultipleChange }: Props) {
  const { t } = useLanguage()
  const rootRef = useRef<HTMLDivElement>(null)
  const inputRef = useRef<HTMLInputElement>(null)
  const [open, setOpen] = useState(false)
  const [query, setQuery] = useState('')
  const [providerFilters, setProviderFilters] = useState<string[]>([])
  const selected = multiple ? values : value ? [value] : []
  const preferenceKey = `preferred-image-model:${userId || 'anonymous'}`
  const providers = useMemo(() => Array.from(models.reduce((items, model) => {
    items.set(model.provider_id, providerName(model))
    return items
  }, new Map<string, string>()).entries()), [models])
  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase()
    return models.filter((model) => {
      const providerMatches = providerFilters.length === 0 || providerFilters.includes(model.provider_id)
      const textMatches = !needle || `${model.display} ${model.provider_id} ${model.model_id}`.toLowerCase().includes(needle)
      return providerMatches && textMatches
    })
  }, [models, providerFilters, query])

  useEffect(() => {
    const close = (event: MouseEvent) => {
      if (!rootRef.current?.contains(event.target as Node)) setOpen(false)
    }
    document.addEventListener('mousedown', close)
    return () => document.removeEventListener('mousedown', close)
  }, [])

  useEffect(() => {
    if (!models.length) return
    const savedKey = localStorage.getItem(preferenceKey)
    const savedModel = models.find((model) => modelKey(model) === savedKey)
    if (savedModel && (!value || modelKey(value) !== savedKey)) onChange(savedModel)
  }, [models, preferenceKey])

  function toggleProvider(providerId: string) {
    setProviderFilters((current) => current.includes(providerId) ? current.filter((id) => id !== providerId) : [...current, providerId])
    setOpen(true)
    window.setTimeout(() => inputRef.current?.focus(), 0)
  }

  return <div ref={rootRef} className={`relative ${className}`}>
    <button type="button" className="flex min-h-10 w-full items-center justify-between gap-2 rounded-xl border bg-background px-3 py-2 text-left text-sm" onClick={() => { setOpen((current) => !current); window.setTimeout(() => inputRef.current?.focus(), 0) }}>
      <span className={selected.length ? '' : 'text-muted-foreground'}>{multiple && selected.length ? t('{count} models selected', { count: selected.length }) : value?.display || t('Select a model')}</span>
      <ChevronDown className={`h-4 w-4 shrink-0 transition-transform ${open ? 'rotate-180' : ''}`} />
    </button>
    {open && <div className="absolute z-50 mt-1 w-full min-w-[280px] rounded-xl border bg-popover p-2 text-popover-foreground shadow-xl">
      <div className="flex min-h-10 flex-wrap items-center gap-1.5 rounded-lg border bg-background px-2 focus-within:ring-2 focus-within:ring-ring">
        <Search className="h-4 w-4 shrink-0 text-muted-foreground" />
        {providerFilters.map((id) => <button type="button" key={id} className="inline-flex max-w-full items-center gap-1 rounded-full bg-primary/10 px-2 py-1 text-xs text-primary" onClick={() => toggleProvider(id)}><span className="truncate">{providers.find(([providerId]) => providerId === id)?.[1] || id}</span><X className="h-3 w-3 shrink-0" /></button>)}
        <input ref={inputRef} className="h-8 min-w-24 flex-1 bg-transparent text-sm outline-none" value={query} onChange={(event) => setQuery(event.target.value)} placeholder={providerFilters.length ? t('Search models') : t('Search models or providers')} />
      </div>
      <div className="mt-2 flex max-h-20 flex-wrap gap-1 overflow-y-auto">
        {providers.map(([id, name]) => <button type="button" key={id} onClick={() => toggleProvider(id)} className={`rounded-full border px-2 py-1 text-xs ${providerFilters.includes(id) ? 'border-primary bg-primary/10 text-primary' : 'text-muted-foreground hover:bg-accent'}`}>{name}</button>)}
      </div>
      <div className="mt-2 max-h-64 overflow-y-auto">
        {filtered.length ? filtered.map((model) => {
          const active = selected.some((item) => modelKey(item) === modelKey(model))
          return <button type="button" key={modelKey(model)} className="flex w-full items-center gap-2 rounded-lg px-2 py-2 text-left text-sm hover:bg-accent disabled:opacity-50" disabled={multiple && !active && selected.length >= 3} onClick={() => {
            if (multiple) {
              const next = active ? selected.filter((item) => modelKey(item) !== modelKey(model)) : [...selected, model]
              if (next.length) { localStorage.setItem(preferenceKey, modelKey(next[0])); onMultipleChange?.(next); onChange(next[0]) }
            } else { localStorage.setItem(preferenceKey, modelKey(model)); onChange(model); setOpen(false); setQuery('') }
          }}><Check className={`h-4 w-4 shrink-0 ${active ? 'opacity-100 text-primary' : 'opacity-0'}`} /><span className="min-w-0"><span className="block truncate">{model.model_id}</span><span className="block truncate text-xs text-muted-foreground">{providerName(model)}</span></span></button>
        }) : <p className="p-4 text-center text-xs text-muted-foreground">{t('No matching models')}</p>}
      </div>
    </div>}
  </div>
}
