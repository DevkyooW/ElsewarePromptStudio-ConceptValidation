import { useEffect, useState } from 'react'
import { useConfigStore } from '@/stores/configStore'
import { getAllConfig, saveSection } from '@/api/config'
import { cn } from '@/lib/utils'
import { Button } from '@/components/ui/Button'
import { Input } from '@/components/ui/Input'
import { Textarea } from '@/components/ui/Textarea'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/Card'
import { Save, Loader2, Folder, Layers } from 'lucide-react'
import { useLanguage } from '@/i18n/LanguageProvider'

const GLOBAL_SECTIONS = [
  { id: 'global', label: 'General', icon: '⚙️' },
  { id: 'database', label: 'Database', icon: '🗄️' },
  { id: 'redis', label: 'Redis', icon: '⚡' },
  { id: 'security', label: 'Security', icon: '🔒' },
  { id: 'ai', label: 'AI Models', icon: '🤖' },
  { id: 'storage', label: 'Storage', icon: '💾' },
]

const MODULE_SECTIONS = [
  { id: 'prompts', label: 'Prompts', icon: '✨' },
  { id: 'knowledge-base', label: 'Knowledge Base', icon: '📚' },
  { id: 'annotation', label: 'Annotation', icon: '🏷️' },
]

export function ConfigPanel() {
  const { t } = useLanguage()
  const {
    activeSection,
    activeModule,
    setActiveSection,
    setSections,
    sections,
    isLoading,
    setLoading,
  } = useConfigStore()

  useEffect(() => {
    loadConfig()
  }, [])

  async function loadConfig() {
    setLoading(true)
    try {
      const config = await getAllConfig()
      setSections(config.sections)
      setActiveSection('global')
    } catch (err) {
      console.error('Failed to load configuration:', err)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="grid h-full gap-6 lg:grid-cols-[260px_1fr]">
      {/* Sidebar — sections as big rounded tiles */}
      <div className="space-y-6">
        <SectionGroup
          title={t('Global')}
          icon={<Folder className="h-3.5 w-3.5" />}
          sections={GLOBAL_SECTIONS}
          activeSection={activeSection}
          activeModule={activeModule}
          onSelect={(id) => setActiveSection(id, false)}
        />
        <SectionGroup
          title={t('Modules')}
          icon={<Layers className="h-3.5 w-3.5" />}
          sections={MODULE_SECTIONS}
          activeSection={activeSection}
          activeModule={activeModule}
          onSelect={(id) => setActiveSection(id, true)}
          module
        />
      </div>

      {/* Content */}
      <div className="overflow-auto">
        {isLoading ? (
          <div className="flex items-center justify-center py-24">
            <Loader2 className="h-8 w-8 animate-spin text-primary" />
          </div>
        ) : activeSection ? (
          <ConfigEditor
            section={activeSection}
            isModule={activeModule}
            sectionData={
              sections[activeModule ? `module:${activeSection}` : activeSection] || {}
            }
            onSave={loadConfig}
          />
        ) : (
          <Card>
            <CardContent className="py-16 text-center text-muted-foreground">
              {t('Select a configuration section')}
            </CardContent>
          </Card>
        )}
      </div>
    </div>
  )
}

interface SectionGroupProps {
  title: string
  icon: React.ReactNode
  sections: Array<{ id: string; label: string; icon: string }>
  activeSection: string | null
  activeModule: boolean
  onSelect: (id: string) => void
  module?: boolean
}

function SectionGroup({
  title,
  icon,
  sections,
  activeSection,
  activeModule,
  onSelect,
  module,
}: SectionGroupProps) {
  const { t } = useLanguage()
  return (
    <div>
      <div className="mb-3 flex items-center gap-1.5 px-1 text-[10px] font-semibold uppercase tracking-[0.18em] text-muted-foreground">
        {icon}
        <span>{title}</span>
      </div>
      <div className="space-y-1.5">
        {sections.map((section) => {
          const isActive =
            activeSection === section.id && activeModule === !!module
          return (
            <button
              key={section.id}
              onClick={() => onSelect(section.id)}
              className={cn(
                'surface-lift flex w-full items-center gap-3 rounded-2xl border px-3 py-2.5 text-left transition-all',
                isActive
                  ? 'border-primary/40 bg-primary text-primary-foreground shadow-md shadow-primary/20'
                  : 'border-border/60 bg-card hover:border-foreground/20',
              )}
            >
              <span
                className={cn(
                  'grid h-9 w-9 flex-shrink-0 place-items-center rounded-xl text-base',
                  isActive
                    ? 'bg-white/20'
                    : 'bg-muted',
                )}
              >
                {section.icon}
              </span>
              <span
                className={cn(
                  'text-sm font-medium',
                  isActive ? 'text-primary-foreground' : 'text-foreground',
                )}
              >
                {t(section.label)}
              </span>
            </button>
          )
        })}
      </div>
    </div>
  )
}

interface ConfigEditorProps {
  section: string
  isModule: boolean
  sectionData: Record<string, unknown>
  onSave: () => void
}

function ConfigEditor({ section, isModule, sectionData, onSave }: ConfigEditorProps) {
  const { t } = useLanguage()
  const { setSections } = useConfigStore()
  const [editedData, setEditedData] = useState<Record<string, unknown>>({})
  const [isSaving, setIsSaving] = useState(false)
  const [message, setMessage] = useState<{ type: 'success' | 'error'; text: string } | null>(null)

  useEffect(() => {
    setEditedData(sectionData as Record<string, unknown>)
  }, [section, isModule, sectionData])

  async function handleSave() {
    setIsSaving(true)
    setMessage(null)
    try {
      await saveSection(section, editedData, isModule ? section : undefined)
      setMessage({ type: 'success', text: t('Configuration saved successfully') })
      onSave()
    } catch (err) {
      setMessage({ type: 'error', text: t('Failed to save configuration') })
    } finally {
      setIsSaving(false)
    }
  }

  function updateField(key: string, value: unknown) {
    setEditedData((prev) => ({ ...prev, [key]: value }))
  }

  const sectionTitle = isModule
    ? `${section.charAt(0).toUpperCase() + section.slice(1)} Module`
    : section.charAt(0).toUpperCase() + section.slice(1)

  return (
    <div className="space-y-6">
      {/* Title bar */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="mb-1 flex items-center gap-2">
            <span className="rounded-full bg-primary/10 px-2.5 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-primary">
              {isModule ? t('Module') : t('Global')}
            </span>
            <span className="text-xs text-muted-foreground">
              File: <code className="rounded bg-muted px-1.5 py-0.5 font-mono">{isModule ? `modules/${section}.yaml` : `${section}.yaml`}</code>
            </span>
          </div>
          <h2 className="text-2xl font-bold tracking-tight">{sectionTitle}</h2>
        </div>
        <Button onClick={handleSave} disabled={isSaving} size="lg">
          {isSaving ? (
            <Loader2 className="h-4 w-4 animate-spin" />
          ) : (
            <Save className="h-4 w-4" />
          )}
          {isSaving ? t('Saving…') : t('Save changes')}
        </Button>
      </div>

      {message && (
        <div
          className={cn(
            'rounded-2xl border p-3 text-sm',
            message.type === 'success'
              ? 'border-[hsl(var(--success)/0.3)] bg-[hsl(var(--success)/0.08)] text-[hsl(var(--success))]'
              : 'border-destructive/30 bg-destructive/10 text-destructive',
          )}
        >
          {message.text}
        </div>
      )}

      <Card>
        <CardHeader>
          <CardTitle>{t('Settings')}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-5">
          {Object.entries(editedData).length === 0 ? (
            <p className="py-8 text-center text-sm text-muted-foreground">
              {t('No configuration values for this section.')}
            </p>
          ) : (
            Object.entries(editedData).map(([key, value]) => (
              <ConfigField
                key={key}
                fieldKey={key}
                value={value}
                onChange={(v) => updateField(key, v)}
              />
            ))
          )}
        </CardContent>
      </Card>
    </div>
  )
}

interface ConfigFieldProps {
  fieldKey: string
  value: unknown
  onChange: (value: unknown) => void
}

function ConfigField({ fieldKey, value, onChange }: ConfigFieldProps) {
  const displayKey = fieldKey.replace(/_/g, ' ')

  if (typeof value === 'boolean') {
    return (
      <label className="flex cursor-pointer items-center justify-between gap-4 rounded-xl border border-transparent px-3 py-2 transition-colors hover:border-border hover:bg-muted/40">
        <span className="text-sm font-medium capitalize">{displayKey}</span>
        <button
          type="button"
          role="switch"
          aria-checked={value}
          onClick={(e) => {
            e.preventDefault()
            onChange(!value)
          }}
          className={cn(
            'relative inline-flex h-6 w-11 flex-shrink-0 items-center rounded-full transition-colors',
            value ? 'bg-primary' : 'bg-muted',
          )}
        >
          <span
            className={cn(
              'inline-block h-5 w-5 transform rounded-full bg-white shadow transition-transform',
              value ? 'translate-x-5' : 'translate-x-0.5',
            )}
          />
        </button>
      </label>
    )
  }

  if (typeof value === 'number') {
    return (
      <div className="space-y-1.5">
        <label className="text-sm font-medium capitalize">{displayKey}</label>
        <Input
          type="number"
          value={value}
          onChange={(e) => onChange(Number(e.target.value))}
        />
      </div>
    )
  }

  if (Array.isArray(value) || (typeof value === 'object' && value !== null)) {
    return (
      <div className="space-y-1.5">
        <label className="text-sm font-medium capitalize">{displayKey}</label>
        <Textarea
          value={JSON.stringify(value, null, 2)}
          onChange={(e) => {
            try {
              onChange(JSON.parse(e.target.value))
            } catch {}
          }}
          className="font-mono text-xs"
          rows={Math.min(10, Math.max(4, JSON.stringify(value, null, 2).split('\n').length))}
        />
      </div>
    )
  }

  return (
    <div className="space-y-1.5">
      <label className="text-sm font-medium capitalize">{displayKey}</label>
      <Input
        type="text"
        value={String(value ?? '')}
        onChange={(e) => onChange(e.target.value)}
      />
    </div>
  )
}
