import { useEffect, useState } from 'react'
import { useConfigStore } from '@/stores/configStore'
import { useAuthStore } from '@/stores/authStore'
import { getAllConfig, listModelOptions, saveSection, testModelConnection, testModelPrompt, type ModelConnectionTestResult, type ModelPromptTestResult } from '@/api/config'
import { cn } from '@/lib/utils'
import { Button } from '@/components/ui/Button'
import { Input } from '@/components/ui/Input'
import { Textarea } from '@/components/ui/Textarea'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/Card'
import { ExternalLink, Folder, Layers, Loader2, PlugZap, Plus, RefreshCw, Save, Trash2 } from 'lucide-react'
import { useLanguage } from '@/i18n/LanguageProvider'

const GLOBAL_SECTIONS = [
  { id: 'global', label: 'General', icon: '⚙️' },
  { id: 'database', label: 'Database', icon: '🗄️' },
  { id: 'redis', label: 'Redis', icon: '⚡' },
  { id: 'security', label: 'Security', icon: '🔒' },
  { id: 'ai', label: 'AI Models', icon: '🤖' },
  { id: 'agents', label: 'Agent Engines', icon: '🧩' },
  { id: 'storage', label: 'Storage', icon: '💾' },
]

const MODULE_SECTIONS = [
  { id: 'prompts', label: 'Prompts', icon: '✨' },
  { id: 'knowledge-base', label: 'Knowledge Base', icon: '📚' },
  { id: 'annotation', label: 'Annotation', icon: '🏷️' },
]

type LlmProtocol = 'openai' | 'openai-chat' | 'openai-responses' | 'anthropic' | 'gemini'
const llmProtocol = (value: unknown): LlmProtocol => ['openai', 'openai-chat', 'openai-responses', 'anthropic', 'gemini'].includes(String(value)) ? String(value) as LlmProtocol : 'openai-chat'

export function ConfigPanel() {
  const { t } = useLanguage()
  const user = useAuthStore((state) => state.user)
  const {
    activeSection,
    activeModule,
    setActiveSection,
    setSections,
    sections,
    isLoading,
    setLoading,
  } = useConfigStore()
  const globalSections = user?.role === 'admin'
    ? GLOBAL_SECTIONS
    : GLOBAL_SECTIONS.filter((section) => !['database', 'redis', 'security', 'agents', 'storage'].includes(section.id))

  useEffect(() => {
    loadConfig()
  }, [])

  async function loadConfig() {
    setLoading(true)
    try {
      const config = await getAllConfig()
      setSections(config.sections)
      const current = useConfigStore.getState()
      const currentKey = current.activeModule ? `module:${current.activeSection}` : current.activeSection
      if (!current.activeSection || !currentKey || !(currentKey in config.sections)) {
        setActiveSection('global')
      }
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
          sections={globalSections}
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
  const [isTestingConnection, setIsTestingConnection] = useState(false)
  const [isTestingPrompt, setIsTestingPrompt] = useState(false)
  const [isLoadingModels, setIsLoadingModels] = useState(false)
  const [message, setMessage] = useState<{ type: 'success' | 'error'; text: string } | null>(null)
  const [connectionResult, setConnectionResult] = useState<ModelConnectionTestResult | null>(null)
  const [promptResult, setPromptResult] = useState<ModelPromptTestResult | null>(null)
  const [availableModels, setAvailableModels] = useState<string[]>([])
  const [modelListError, setModelListError] = useState<string | null>(null)

  useEffect(() => {
    if (section === 'ai' && !isModule) {
      const connection = (sectionData.model_connection || {}) as Record<string, unknown>
      const { mode, name, protocol, endpoint, use_full_endpoint, ...remainingConnection } = connection
      setEditedData({
        ...sectionData,
        model_connection: {
          mode,
          name,
          protocol,
          endpoint,
          use_full_endpoint: Boolean(use_full_endpoint),
          ...remainingConnection,
        },
      })
    } else {
      setEditedData(sectionData as Record<string, unknown>)
    }
    setAvailableModels([])
    setModelListError(null)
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

  async function handleTestConnection() {
    const connection = (editedData.model_connection || {}) as Record<string, unknown>
    const tiers = (editedData.model_tiers || {}) as Record<string, Record<string, unknown>>
    const models = Object.fromEntries(
      ['tier_1', 'tier_2', 'tier_3'].map((tier) => [tier, String(tiers[tier]?.model || '')]),
    )
    setIsTestingConnection(true)
    setConnectionResult(null)
    setPromptResult(null)
    setMessage(null)
    try {
      setConnectionResult(await testModelConnection({
        mode: connection.mode === '9router' ? '9router' : 'custom',
        protocol: llmProtocol(connection.protocol),
        endpoint: String(connection.endpoint || ''),
        use_full_endpoint: Boolean(connection.use_full_endpoint),
        api_key: String(connection.api_key || ''),
        models,
      }))
    } catch (err: any) {
      setConnectionResult({
        connected: false,
        models_verified: false,
        endpoint: String(connection.endpoint || ''),
        message: connectionTestError(err, t('Unable to test model connection')),
      })
    } finally {
      setIsTestingConnection(false)
    }
  }

  function modelListRequest(data = editedData) {
    const connection = (data.model_connection || {}) as Record<string, unknown>
    const tiers = (data.model_tiers || {}) as Record<string, Record<string, unknown>>
    return {
      mode: connection.mode === '9router' ? '9router' as const : 'custom' as const,
      protocol: llmProtocol(connection.protocol),
      endpoint: String(connection.endpoint || ''),
      use_full_endpoint: Boolean(connection.use_full_endpoint),
      api_key: String(connection.api_key || ''),
      models: Object.fromEntries(['tier_1', 'tier_2', 'tier_3'].map((tier) => [tier, String(tiers[tier]?.model || '')])),
    }
  }

  async function loadModelOptions(data = editedData) {
    setIsLoadingModels(true)
    setModelListError(null)
    try {
      const result = await listModelOptions(modelListRequest(data))
      if (!result.success) throw new Error(result.message || t('Unable to fetch model list'))
      setAvailableModels(result.models)
    } catch (err: any) {
      setAvailableModels([])
      setModelListError(connectionTestError(err, t('Unable to fetch model list')))
    } finally {
      setIsLoadingModels(false)
    }
  }

  async function handlePromptTest() {
    const connection = (editedData.model_connection || {}) as Record<string, unknown>
    const tiers = (editedData.model_tiers || {}) as Record<string, Record<string, unknown>>
    const models = Object.fromEntries(['tier_1', 'tier_2', 'tier_3'].map((tier) => [tier, String(tiers[tier]?.model || '')]))
    const model = models.tier_2 || models.tier_1 || models.tier_3
    if (!model) return
    setIsTestingPrompt(true)
    setPromptResult(null)
    try {
      setPromptResult(await testModelPrompt({
        mode: connection.mode === '9router' ? '9router' : 'custom',
        protocol: llmProtocol(connection.protocol),
        endpoint: String(connection.endpoint || ''),
        use_full_endpoint: Boolean(connection.use_full_endpoint),
        api_key: String(connection.api_key || ''),
        models,
        model,
      }))
    } catch (err: any) {
      setPromptResult({ responded: false, endpoint: String(connection.endpoint || ''), message: connectionTestError(err, t('Unable to run zero-token model test')) })
    } finally {
      setIsTestingPrompt(false)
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
        <div className="flex flex-wrap items-center gap-2">
          {section === 'ai' && !isModule && (editedData.model_connection as Record<string, unknown> | undefined)?.mode === '9router' && (
            <a
              href={import.meta.env.DEV ? 'http://localhost:20128' : `${window.location.origin}/router/`}
              target="_blank"
              rel="noreferrer"
              className="inline-flex h-11 items-center justify-center gap-2 rounded-full border border-input bg-background px-5 text-sm font-medium shadow-sm transition-colors hover:bg-accent"
            >
              <ExternalLink className="h-4 w-4" />
              {t('Open 9router console')}
            </a>
          )}
          {section === 'ai' && !isModule && <Button variant="outline" onClick={handleTestConnection} disabled={isTestingConnection} size="lg">
            {isTestingConnection ? <Loader2 className="h-4 w-4 animate-spin" /> : <PlugZap className="h-4 w-4" />}
            {isTestingConnection ? t('Testing connection…') : t('Test connection')}
          </Button>}
          <Button onClick={handleSave} disabled={isSaving} size="lg">
            {isSaving ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Save className="h-4 w-4" />
            )}
            {isSaving ? t('Saving…') : t('Save changes')}
          </Button>
        </div>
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

      {connectionResult && <div className={cn('rounded-2xl border p-4 text-sm', connectionResult.connected ? 'border-[hsl(var(--success)/0.3)] bg-[hsl(var(--success)/0.08)]' : 'border-destructive/30 bg-destructive/10')}>
        <p className="font-medium">{connectionResult.connected ? t('Connection succeeded') : t('Connection failed')}</p>
        <p className="mt-1 text-muted-foreground">{t(connectionResult.message)}</p>
        <p className="mt-2 break-all font-mono text-xs text-muted-foreground">{connectionResult.endpoint}{connectionResult.latency_ms !== undefined ? ` · ${connectionResult.latency_ms} ms` : ''}</p>
        {connectionResult.models && <div className="mt-3 flex flex-wrap gap-2">{connectionResult.models.map((item) => <span key={item.tier} className={cn('rounded-full border px-2 py-1 text-xs', item.available ? 'border-[hsl(var(--success)/0.3)]' : 'border-destructive/30')}><b>{item.tier}</b>: {item.model || t('Not configured')} · {item.available ? t('Available') : t('Not found')}</span>)}</div>}
        {connectionResult.can_prompt_test && <Button className="mt-3" variant="outline" onClick={handlePromptTest} disabled={isTestingPrompt}>{isTestingPrompt ? <Loader2 className="h-4 w-4 animate-spin" /> : <PlugZap className="h-4 w-4" />}{isTestingPrompt ? t('Testing model…') : t('Run zero-token model test')}</Button>}
        <p className="mt-3 text-xs text-muted-foreground">{t('This check only calls the model-list endpoint and does not generate text or consume generation tokens.')}</p>
      </div>}

      {promptResult && <div className={cn('rounded-2xl border p-4 text-sm', promptResult.responded ? 'border-[hsl(var(--success)/0.3)] bg-[hsl(var(--success)/0.08)]' : 'border-destructive/30 bg-destructive/10')}>
        <p className="font-medium">{promptResult.responded ? t('Model test succeeded') : t('Model test failed')}</p>
        <p className="mt-1 text-muted-foreground">{t(promptResult.message)}</p>
        {promptResult.preview && <pre className="mt-3 whitespace-pre-wrap rounded-lg border bg-background p-3 text-xs">{promptResult.preview}</pre>}
        <p className="mt-2 break-all font-mono text-xs text-muted-foreground">{promptResult.endpoint}{promptResult.latency_ms !== undefined ? ` · ${promptResult.latency_ms} ms` : ''}</p>
      </div>}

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
            Object.entries(editedData).map(([key, value]) => key === 'model_tiers' && section === 'ai' && !isModule ? (
              <ModelSelectionEditor key={key} value={value as Record<string, Record<string, unknown>>} models={availableModels} loading={isLoadingModels} error={modelListError} onRefresh={loadModelOptions} onChange={(next) => updateField(key, next)} />
            ) : key === 'model_connection' && section === 'ai' && !isModule ? (
              <LlmConnectionEditor key={key} value={value as Record<string, unknown>} onChange={(next) => updateField(key, next)} />
            ) : (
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

function LlmConnectionEditor({ value, onChange }: { value: Record<string, unknown>; onChange: (value: Record<string, unknown>) => void }) {
  const { t } = useLanguage()
  const managed = value.mode === '9router'
  const update = (key: string, next: unknown) => onChange({ ...value, [key]: next })

  return <div className="space-y-4 rounded-xl border bg-muted/20 p-4">
    <div>
      <h3 className="text-sm font-semibold">{t('LLM connection')}</h3>
      <p className="mt-1 text-xs text-muted-foreground">{t('9Router uses the server-managed internal address. Custom connection settings are only shown in custom mode.')}</p>
    </div>
    <div className="space-y-1.5">
      <label className="text-sm font-medium">{t('Mode')}</label>
      <select className="h-10 w-full rounded-xl border bg-background px-3 text-sm" value={managed ? '9router' : 'custom'} onChange={(event) => update('mode', event.target.value)}>
        <option value="9router">9Router</option>
        <option value="custom">{t('Custom provider')}</option>
      </select>
    </div>
    {managed ? (
      <div className="rounded-xl border border-[hsl(var(--success)/0.3)] bg-[hsl(var(--success)/0.08)] p-3 text-sm text-[hsl(var(--success))]">
        {t('The internal 9Router Endpoint is configured by the server; no Endpoint or API key is required here.')}
      </div>
    ) : <div className="space-y-4 border-t pt-4">
      <ConfigField fieldKey="protocol" value={value.protocol ?? 'openai-chat'} onChange={(next) => update('protocol', next)} />
      <ConfigField fieldKey="endpoint" value={value.endpoint ?? ''} onChange={(next) => update('endpoint', next)} />
      <ConfigField fieldKey="use_full_endpoint" value={Boolean(value.use_full_endpoint)} onChange={(next) => update('use_full_endpoint', next)} />
      <ConfigField fieldKey="api_key" value={value.api_key ?? ''} onChange={(next) => update('api_key', next)} />
    </div>}
  </div>
}

function connectionTestError(error: any, fallback: string) {
  const detail = error?.response?.data?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) return detail.map((item) => item?.msg).filter(Boolean).join('; ') || fallback
  if (typeof detail?.message === 'string') return detail.message
  return error?.message || fallback
}

interface ConfigFieldProps {
  fieldKey: string
  value: unknown
  onChange: (value: unknown) => void
}

const ENUM_OPTIONS: Record<string, string[]> = {
  preferred_engine: ['opencode', 'claude-code', 'native'],
  algorithm: ['HS256', 'HS384', 'HS512', 'RS256', 'RS384', 'RS512'],
  tool: ['claude-code', 'mimo-code', 'hermes-code'],
  format: ['markdown', 'json', 'text', 'jsonl'],
  default_format: ['json', 'jsonl', 'markdown'],
  permission_mode: ['acceptEdits', 'default', 'dontAsk', 'bypassPermissions'],
  model_tier: ['tier_1', 'tier_2', 'tier_3'],
  score_model_tier: ['tier_1', 'tier_2', 'tier_3'],
  mode: ['9router', 'custom'],
  protocol: ['openai-chat', 'openai-responses', 'anthropic', 'gemini'],
}

function ModelSelectionEditor({ value, models, loading, error, onRefresh, onChange }: { value: Record<string, Record<string, unknown>>; models: string[]; loading: boolean; error: string | null; onRefresh: () => void; onChange: (value: Record<string, Record<string, unknown>>) => void }) {
  const { t } = useLanguage()
  return <div className="space-y-4 rounded-xl border bg-muted/20 p-4"><div className="flex flex-wrap items-center justify-between gap-2"><div><h3 className="text-sm font-semibold">{t('Model selection')}</h3>{error && <p className="mt-1 text-xs text-destructive">{t('Model list unavailable')}: {t(error)}</p>}</div><Button type="button" variant="outline" size="sm" onClick={onRefresh} disabled={loading}>{loading ? <Loader2 className="animate-spin" /> : <RefreshCw />}{t('Refresh model list')}</Button></div>{['tier_1', 'tier_2', 'tier_3'].map((tier) => { const current = value[tier] || {}; const model = String(current.model || ''); return <div key={tier} className="grid gap-3 border-t pt-4 md:grid-cols-[140px_1fr]"><div><p className="text-sm font-medium">{t(tier === 'tier_1' ? 'Fast model' : tier === 'tier_2' ? 'Default model' : 'Advanced model')}</p><p className="mt-1 text-xs text-muted-foreground">{String(current.description || '')}</p></div><div className="space-y-2">{models.length > 0 && <select className="h-10 w-full rounded-xl border bg-background px-3 text-sm" value={models.includes(model) ? model : ''} onChange={(event) => event.target.value && onChange({ ...value, [tier]: { ...current, model: event.target.value } })}><option value="">{t('Choose from available models')}</option>{models.map((item) => <option key={item} value={item}>{item}</option>)}</select>}<Input value={model} placeholder={t('Enter a model name manually')} onChange={(event) => onChange({ ...value, [tier]: { ...current, model: event.target.value } })} /></div></div>})}</div>
}

const NUMBER_LIMITS: Record<string, [number, number, number]> = {
  pool_size: [1, 100, 1],
  max_overflow: [0, 200, 1],
  max_connections: [1, 100, 1],
  max_concurrent: [1, 20, 1],
  max_concurrent_sessions: [1, 20, 1],
  max_turns: [1, 100, 1],
  timeout: [1, 3600, 1],
  timeout_seconds: [30, 600, 1],
  per_session_timeout_seconds: [30, 3600, 1],
  conversation_retention_months: [1, 6, 1],
  max_size_mb: [1, 500, 1],
}

const MAX_TOKEN_OPTIONS = [
  1_024,
  2_048,
  4_096,
  8_192,
  16_384,
  32_768,
  65_536,
  131_072,
  262_144,
  524_288,
  1_048_576,
]

function formatTokenLimit(value: number) {
  if (value === 1_048_576) return '1M'
  if (value >= 1_024) return `${value / 1_024}K`
  return String(value)
}

function labelFor(fieldKey: string) {
  const labels: Record<string, string> = {
    app_name: 'App Name', log_level: 'Log Level', data_dir: 'Data Directory', assets_dir: 'Assets Directory', temp_dir: 'Temporary Directory',
    uploads: 'Uploads', max_size_mb: 'Maximum Size (MB)', allowed_image_types: 'Allowed Image Types', allowed_video_types: 'Allowed Video Types', allowed_document_types: 'Allowed Document Types',
    backup: 'Backup', max_backups: 'Maximum Backups', backup_dir: 'Backup Directory', url: 'Connection URL', pool_size: 'Pool Size', max_overflow: 'Maximum Overflow', pool_timeout: 'Pool Timeout', pool_recycle: 'Pool Recycle', echo_sql: 'Log SQL',
    secret_key: 'Secret Key', access_token_expire_minutes: 'Access Token Expiry (Minutes)', refresh_token_expire_days: 'Refresh Token Expiry (Days)', origins: 'Allowed Origins', allow_credentials: 'Allow Credentials', allow_methods: 'Allowed Methods', allow_headers: 'Allowed Headers', expose_headers: 'Exposed Headers',
    rate_limiting: 'Rate Limiting', default: 'Default Limit', auth: 'Authentication Limit', ai: 'AI Limit', burst_api: 'API Burst', burst_auth: 'Authentication Burst', burst_ai: 'AI Burst', ssl: 'SSL', certfile: 'Certificate File', keyfile: 'Key File', headers: 'Security Headers', hsts_max_age: 'HSTS Max Age', csp_policy: 'Content Security Policy', trusted_hosts: 'Trusted Hosts',
    max_connections: 'Maximum Connections', socket_timeout: 'Socket Timeout', decode_responses: 'Decode Responses', batch: 'Batch', dialogue: 'Dialogue', camera: 'Camera', output: 'Output', validation: 'Validation', extraction: 'Extraction', chapters: 'Chapters', episode_scoping: 'Episode Scope', comparison: 'Comparison', scoring: 'Scoring', export: 'Export', storage: 'Storage', ui: 'Interface',
    auto_trigger: 'Auto Trigger', auto_score: 'Auto Score', initial_criteria: 'Initial Criteria', include_original: 'Include Original', include_modified: 'Include Modified', include_comparison: 'Include Comparison', include_statistics: 'Include Statistics', auto_save: 'Auto Save', default_view: 'Default View', auto_extract_characters: 'Auto Extract Characters', auto_extract_relationships: 'Auto Extract Relationships', auto_extract_scenes: 'Auto Extract Scenes', auto_extract_worldview: 'Auto Extract Worldview', auto_extract_props: 'Auto Extract Props', auto_extract_abilities: 'Auto Extract Abilities', model_tiers: 'Model selection', preferred_engine: 'Preferred Agent Engine', conversation_retention_months: 'Agent conversation retention (months)', runner_url: 'Runner URL', request_timeout_seconds: 'Request Timeout (Seconds)', use_full_endpoint: 'Use full Endpoint URL',
  }
  return labels[fieldKey] || fieldKey.replace(/_/g, ' ').replace(/\b\w/g, (letter) => letter.toUpperCase())
}

function ConfigField({ fieldKey, value, onChange }: ConfigFieldProps) {
  const { t } = useLanguage()
  const label = t(labelFor(fieldKey))

  if (typeof value === 'boolean') {
    return (
      <label className="flex cursor-pointer items-center justify-between gap-4 rounded-xl border border-transparent px-3 py-2 transition-colors hover:border-border hover:bg-muted/40">
        <span className="text-sm font-medium">{label}</span>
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
    if (fieldKey === 'max_tokens') {
      return <MaxTokensField label={label} value={value} onChange={onChange} />
    }
    return <NumberField fieldKey={fieldKey} label={label} value={value} onChange={onChange} />
  }

  if (Array.isArray(value)) {
    return <ArrayEditor fieldKey={fieldKey} label={label} items={value} onChange={onChange} />
  }

  if (typeof value === 'object' && value !== null) {
    return (
      <div className="space-y-3 rounded-xl border bg-muted/20 p-4">
        <h3 className="text-sm font-semibold">{label}</h3>
        <ConfigObjectEditor value={value as Record<string, unknown>} onChange={onChange} />
      </div>
    )
  }

  const options = ENUM_OPTIONS[fieldKey]
  if (options) {
    return (
      <div className="space-y-1.5">
        <label className="text-sm font-medium">{label}</label>
        <select
          className="h-10 w-full rounded-xl border bg-background px-3 text-sm"
          value={String(value ?? '')}
          onChange={(event) => onChange(event.target.value)}
        >
          {options.map((option) => <option key={option} value={option}>{t(option === 'native' ? 'Native' : option === 'opencode' ? 'Opencode' : option === 'claude-code' ? 'Claude Code' : option)}</option>)}
        </select>
      </div>
    )
  }

  const sensitive = /(key|secret|password|token)/i.test(fieldKey)
  const longText = /(policy|criteria|description)/i.test(fieldKey) || String(value ?? '').length > 90

  return (
    <div className="space-y-1.5">
      <label className="text-sm font-medium">{label}</label>
      {longText ? (
        <Textarea value={String(value ?? '')} onChange={(event) => onChange(event.target.value)} rows={3} />
      ) : (
        <><Input type={sensitive ? 'password' : 'text'} value={String(value ?? '')} onChange={(event) => onChange(event.target.value)} />{fieldKey === 'endpoint' && <p className="text-xs font-normal text-muted-foreground">{t('By default, enter the service root and the protocol path is appended automatically, for example https://api.openai.com/v1. Enable full Endpoint URL only for a non-standard final path.')}</p>}</>
      )}
    </div>
  )
}

function MaxTokensField({ label, value, onChange }: { label: string; value: number; onChange: (value: unknown) => void }) {
  const options = MAX_TOKEN_OPTIONS.includes(value) ? MAX_TOKEN_OPTIONS : [...MAX_TOKEN_OPTIONS, value].sort((left, right) => left - right)

  return (
    <div className="space-y-2">
      <label className="text-sm font-medium">{label}</label>
      <div className="grid gap-2 sm:grid-cols-[minmax(0,1fr)_132px]">
        <select
          className="h-10 w-full rounded-xl border bg-background px-3 text-sm"
          value={value}
          onChange={(event) => onChange(Number(event.target.value))}
        >
          {options.map((option) => (
            <option key={option} value={option}>{formatTokenLimit(option)} ({option.toLocaleString()})</option>
          ))}
        </select>
        <Input
          type="number"
          min={256}
          max={1_048_576}
          step={256}
          value={value}
          onChange={(event) => onChange(Number(event.target.value))}
        />
      </div>
    </div>
  )
}

function NumberField({ fieldKey, label, value, onChange }: { fieldKey: string; label: string; value: number; onChange: (value: unknown) => void }) {
  const limits = NUMBER_LIMITS[fieldKey] || [0, Math.max(100, Math.ceil(value * 2)), 1]
  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between gap-3">
        <label className="text-sm font-medium">{label}</label>
        <Input className="w-28" type="number" min={limits[0]} max={limits[1]} step={limits[2]} value={value} onChange={(event) => onChange(Number(event.target.value))} />
      </div>
      <input className="h-2 w-full cursor-pointer accent-primary" type="range" min={limits[0]} max={limits[1]} step={limits[2]} value={Math.min(limits[1], Math.max(limits[0], value))} onChange={(event) => onChange(Number(event.target.value))} />
    </div>
  )
}

function ConfigObjectEditor({ value, onChange }: { value: Record<string, unknown>; onChange: (value: unknown) => void }) {
  return (
    <div className="space-y-4">
      {Object.entries(value).map(([key, child]) => (
        <ConfigField key={key} fieldKey={key} value={child} onChange={(next) => onChange({ ...value, [key]: next })} />
      ))}
    </div>
  )
}

function ArrayEditor({ fieldKey, label, items, onChange }: { fieldKey: string; label: string; items: unknown[]; onChange: (value: unknown) => void }) {
  const { t } = useLanguage()
  const addItem = () => {
    const sample = items[0]
    const next = typeof sample === 'number' ? 0 : typeof sample === 'boolean' ? false : typeof sample === 'object' && sample !== null ? {} : ''
    onChange([...items, next])
  }

  return (
    <div className="space-y-2 rounded-xl border border-dashed p-3">
      <div className="flex items-center justify-between gap-3">
        <label className="text-sm font-medium">{label}</label>
        <Button type="button" variant="outline" size="sm" onClick={addItem}><Plus className="h-3.5 w-3.5" />{t('Add item')}</Button>
      </div>
      {items.length === 0 ? <p className="text-xs text-muted-foreground">{t('No items')}</p> : items.map((item, index) => (
        <div key={index} className="flex items-start gap-2">
          <div className="min-w-0 flex-1">
            {typeof item === 'object' && item !== null ? (
              <ConfigObjectEditor value={item as Record<string, unknown>} onChange={(next) => onChange(items.map((entry, itemIndex) => itemIndex === index ? next : entry))} />
            ) : (
              <Input type={typeof item === 'number' ? 'number' : 'text'} value={String(item ?? '')} onChange={(event) => onChange(items.map((entry, itemIndex) => itemIndex === index ? (typeof item === 'number' ? Number(event.target.value) : event.target.value) : entry))} />
            )}
          </div>
          <Button type="button" variant="ghost" size="icon" aria-label={t('Remove item')} onClick={() => onChange(items.filter((_, itemIndex) => itemIndex !== index))}><Trash2 className="h-4 w-4" /></Button>
        </div>
      ))}
    </div>
  )
}
