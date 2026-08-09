import { FormEvent, useCallback, useEffect, useState } from 'react'
import {
  ArrowLeft,
  AlertCircle,
  CheckCircle2,
  Database,
  ExternalLink,
  Eye,
  EyeOff,
  Globe,
  Loader2,
  Plus,
  RefreshCw,
  Save,
  Search,
  Settings,
  Trash2,
  X,
  Zap,
} from 'lucide-react'
import { Button } from '@/components/ui/Button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/Card'
import { Input } from '@/components/ui/Input'
import { Badge } from '@/components/ui/Badge'
import { useLanguage } from '@/i18n/LanguageProvider'
import { useImageGenStore } from '@/stores/imagegenStore'
import {
  addModel,
  createProvider,
  deleteProvider,
  discoverModels,
  fetchAvailableModels,
  getAllConfiguredModels,
  getProvider,
  listProviders,
  removeModel,
  testProviderModel,
  updateProvider,
  type ProviderSummary,
  type ModelCapabilities,
} from '@/api/imagegenHub'
import { cn } from '@/lib/utils'
import { useAuthStore } from '@/stores/authStore'
import { listUsers } from '@/api/users'
import type { User } from '@/api/auth'
import type { ProviderAccess } from '@/api/imagegenHub'

const PROTOCOLS = [
  { value: 'openai-images', label: 'OpenAI Images API', description: 'OpenAI-compatible /images/generations API' },
  { value: 'openai-chat', label: 'OpenAI Chat Completions', description: 'Standard OpenAI-compatible image generation via chat' },
  { value: 'openai-responses', label: 'OpenAI Responses API', description: 'OpenAI Responses API with image output' },
  { value: 'gemini', label: 'Google Gemini', description: 'Gemini native image generation API' },
]

const PROVIDER_PRESETS = [
  { value: '', label: 'Custom' },
  { value: 'volcengine-ark', label: '火山引擎（方舟）' },
]

interface Props {
  onRefresh: () => void
}

export function ImageGenConfigPanel({ onRefresh }: Props) {
  const { t } = useLanguage()
  const {
    providers, setProviders,
    configView, setConfigView,
    editingProvider, setEditingProvider,
    setAllModels,
  } = useImageGenStore()
  const user = useAuthStore((state) => state.user)

  const loadProviders = useCallback(async () => {
    try {
      const p = await listProviders()
      setProviders(p)
    } catch { /* ignore */ }
  }, [setProviders])

  useEffect(() => {
    loadProviders()
  }, [loadProviders])

  function handleAdd() {
    setEditingProvider(null)
    setConfigView('add')
  }

  async function handleEdit(p: ProviderSummary) {
    try {
      setEditingProvider(await getProvider(p.provider_id))
      setConfigView('edit')
    } catch { /* permissions may have changed since the list loaded */ }
  }

  function handleBack() {
    setConfigView('list')
    setEditingProvider(null)
    loadProviders()
    getAllConfiguredModels().then(setAllModels).catch(() => {})
    onRefresh()
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Settings className="h-5 w-5 text-primary" />
          {t('Provider Settings')}
        </CardTitle>
      </CardHeader>
      <CardContent>
        {configView === 'list' && (
          <ProviderList
            providers={providers}
            onAdd={handleAdd}
            onEdit={handleEdit}
            currentUserId={user?.user_id || ''}
            isAdmin={user?.role === 'admin'}
            onDelete={async (id) => {
              await deleteProvider(id)
              loadProviders()
            }}
          />
        )}
        {configView === 'add' && (
          <ProviderForm
            onBack={handleBack}
          />
        )}
        {configView === 'edit' && editingProvider && (
          <ProviderForm
            provider={editingProvider}
            onBack={handleBack}
          />
        )}
      </CardContent>
    </Card>
  )
}

// ==================== Provider List ====================

function ProviderList({
  providers,
  onAdd,
  onEdit,
  onDelete,
  currentUserId,
  isAdmin,
}: {
  providers: ProviderSummary[]
  onAdd: () => void
  onEdit: (p: ProviderSummary) => void
  onDelete: (id: string) => void
  currentUserId: string
  isAdmin: boolean
}) {
  const { t } = useLanguage()
  const [deletingId, setDeletingId] = useState<string | null>(null)

  const protocolIcons: Record<string, React.ReactNode> = {
    'openai-chat': <Zap className="h-4 w-4" />,
    'openai-responses': <Database className="h-4 w-4" />,
    'gemini': <Globe className="h-4 w-4" />,
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-col items-stretch justify-between gap-3 sm:flex-row sm:items-center">
        <p className="text-sm text-muted-foreground">
          {t('Configure image generation providers. Each provider can have up to 10 models.')}
        </p>
        <Button onClick={onAdd}>
          <Plus className="h-4 w-4" />
          {t('Add Provider')}
        </Button>
      </div>

      {providers.length === 0 ? (
        <div className="rounded-xl border-2 border-dashed p-8 text-center">
          <p className="text-sm text-muted-foreground">{t('No providers configured yet.')}</p>
          <p className="mt-1 text-xs text-muted-foreground">
            {t('Add a provider to start generating images.')}
          </p>
        </div>
      ) : (
        <div className="space-y-3">
          {providers.map((p) => (
            <div
              key={p.provider_id}
              className="flex flex-col items-stretch gap-3 rounded-xl border p-3 transition-colors hover:bg-accent/30 sm:flex-row sm:items-center sm:gap-4 sm:p-4"
            >
              <div className="grid h-10 w-10 place-items-center rounded-xl bg-muted">
                {protocolIcons[p.protocol] || <Settings className="h-4 w-4" />}
              </div>
              <div className="min-w-0 flex-1">
                <div className="flex items-center gap-2">
                  <span className="font-medium">{p.name}</span>
                  <Badge variant="outline" className="text-xs">{p.protocol}</Badge>
                </div>
                <p className="truncate text-xs text-muted-foreground">{p.endpoint}</p>
              </div>
              <div className="flex items-center gap-1 text-xs text-muted-foreground sm:ml-auto">
                <Database className="h-3 w-3" />
                <span>{p.models.length} {t('models')}</span>
              </div>
              <div className="flex items-center justify-end gap-1">
                {(isAdmin || Boolean(currentUserId && p.owner_id && p.owner_id === currentUserId)) && <Button variant="ghost" size="icon" onClick={() => onEdit(p)} title={t('Edit')}>
                  <ExternalLink className="h-4 w-4" />
                </Button>}
                {(isAdmin || Boolean(currentUserId && p.owner_id && p.owner_id === currentUserId)) && (deletingId === p.provider_id ? (
                  <div className="flex items-center gap-1">
                    <Button variant="destructive" size="sm" onClick={() => { onDelete(p.provider_id); setDeletingId(null) }}>
                      {t('Confirm')}
                    </Button>
                    <Button variant="ghost" size="sm" onClick={() => setDeletingId(null)}>
                      {t('Cancel')}
                    </Button>
                  </div>
                ) : (
                  <Button variant="ghost" size="icon" onClick={() => setDeletingId(p.provider_id)} title={t('Delete')}>
                    <Trash2 className="h-4 w-4 text-destructive" />
                  </Button>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

// ==================== Provider Form ====================

function ProviderForm({
  provider,
  onBack,
}: {
  provider?: ProviderSummary
  onBack: () => void
}) {
  const { t } = useLanguage()
  const isAdmin = useAuthStore((state) => state.user?.role === 'admin')
  const [name, setName] = useState(provider?.name || '')
  const [protocol, setProtocol] = useState(provider?.protocol || 'openai-chat')
  const [endpoint, setEndpoint] = useState(provider?.endpoint || '')
  const [apiKey, setApiKey] = useState(provider?.api_key || '')
  const [preset, setPreset] = useState(provider?.preset || '')
  const [useFullEndpoint, setUseFullEndpoint] = useState(provider?.use_full_endpoint || false)
  const [showApiKey, setShowApiKey] = useState(false)
  const [models, setModels] = useState<string[]>(provider?.models || [])
  const [modelCapabilities, setModelCapabilities] = useState<Record<string, ModelCapabilities>>(provider?.model_capabilities || {})
  const [newModelId, setNewModelId] = useState('')
  const [availableModels, setAvailableModels] = useState<string[]>([])
  const [selectedAvailable, setSelectedAvailable] = useState<string[]>([])
  const [modelSearch, setModelSearch] = useState('')
  const [modelDialogOpen, setModelDialogOpen] = useState(false)
  const [fetchingModels, setFetchingModels] = useState(false)
  const [testingModel, setTestingModel] = useState<string | null>(null)
  const [modelTestResults, setModelTestResults] = useState<Record<string, { ok: boolean; message: string }>>({})
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [configuredModel, setConfiguredModel] = useState<string | null>(null)
  const [users, setUsers] = useState<User[]>([])
  const [accessControl, setAccessControl] = useState<ProviderAccess>(provider?.access_control || {
    server_wide: true, user_ids: [], groups: [], models: {},
  })

  const isEdit = !!provider

  useEffect(() => {
    setModelTestResults({})
  }, [protocol, endpoint, apiKey, useFullEndpoint])

  useEffect(() => {
    if (isAdmin) listUsers().then(setUsers).catch(() => setUsers([]))
  }, [isAdmin])

  async function handleSubmit(e: FormEvent) {
    e.preventDefault()
    if (!name.trim() || !endpoint.trim()) return
    if (models.length === 0) {
      setError(t('Add at least one model before saving the provider.'))
      return
    }

    setBusy(true)
    setError(null)

    try {
      if (isEdit && provider) {
        const data: Record<string, unknown> = { name, protocol, endpoint, preset, use_full_endpoint: useFullEndpoint, models, model_capabilities: modelCapabilities, access_control: accessControl }
        if (apiKey) data.api_key = apiKey
        await updateProvider(provider.provider_id, data)
      } else {
        await createProvider({ name, protocol, endpoint, api_key: apiKey, preset, models, use_full_endpoint: useFullEndpoint, model_capabilities: modelCapabilities, access_control: accessControl })
      }
      onBack()
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : String(err))
    } finally {
      setBusy(false)
    }
  }

  function addDraftModel() {
    const model = newModelId.trim()
    if (!model || models.includes(model) || models.length >= 10) return
    setModels((current) => [...current, model])
    setModelCapabilities((current) => ({ ...current, [model]: { web_search: false, sequential_image_generation: false } }))
    setNewModelId('')
  }

  async function handleDiscoverModels() {
    if (!endpoint.trim()) {
      setError(t('Enter an endpoint before fetching models.'))
      return
    }
    setFetchingModels(true)
    setError(null)
    try {
      const found = await discoverModels({ protocol, endpoint, api_key: apiKey, preset, use_full_endpoint: useFullEndpoint })
      setAvailableModels(found)
      setSelectedAvailable([])
      setModelSearch('')
      setModelDialogOpen(true)
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : t('Failed to fetch the model list. Add a model manually.'))
    } finally {
      setFetchingModels(false)
    }
  }

  function addSelectedModels() {
    const additions = selectedAvailable.filter((model) => !models.includes(model)).slice(0, 10 - models.length)
    setModels((current) => [...current, ...additions])
    setModelCapabilities((current) => ({
      ...current,
      ...Object.fromEntries(additions.map((model) => [model, { web_search: false, sequential_image_generation: false }])),
    }))
    setModelDialogOpen(false)
    setSelectedAvailable([])
  }

  async function handleTestModel(model: string) {
    setTestingModel(model)
    setModelTestResults((current) => { const next = { ...current }; delete next[model]; return next })
    try {
      await testProviderModel({
        protocol,
        endpoint,
        api_key: apiKey,
        preset,
        use_full_endpoint: useFullEndpoint,
        model_id: model,
      })
      setModelTestResults((current) => ({ ...current, [model]: { ok: true, message: t('Connection and model ID verified.') } }))
    } catch (err: unknown) {
      const detail = typeof err === 'object' && err !== null && 'response' in err
        ? (err as { response?: { data?: { detail?: string } } }).response?.data?.detail
        : undefined
      setModelTestResults((current) => ({ ...current, [model]: { ok: false, message: detail || (err instanceof Error ? err.message : t('Model connection test failed.')) } }))
    } finally {
      setTestingModel(null)
    }
  }

  return (
    <div className="space-y-4">
      <Button variant="ghost" size="sm" onClick={onBack}>
        <ArrowLeft className="h-4 w-4" />
        {t('Back')}
      </Button>

      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="space-y-1.5">
          <label className="text-sm font-medium">{t('Provider Preset')}</label>
          <select
            className="h-10 w-full rounded-xl border bg-background px-3 text-sm"
            value={preset}
            onChange={(e) => {
              const value = e.target.value
              setPreset(value)
              if (value === 'volcengine-ark') {
                setName('火山引擎（方舟）')
                setProtocol('openai-images')
                setEndpoint('https://ark.cn-beijing.volces.com/api/v3')
                setUseFullEndpoint(false)
              }
            }}
          >
            {PROVIDER_PRESETS.map((item) => <option key={item.value} value={item.value}>{t(item.label)}</option>)}
          </select>
          {preset === 'volcengine-ark' && <p className="text-xs text-muted-foreground">{t('Seedream requests automatically use the Ark image generation format; only the API key and model IDs are required.')}</p>}
        </div>
        <div className="space-y-1.5">
          <label className="text-sm font-medium">{t('Provider Name')}</label>
          <Input
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder={t('e.g. My OpenAI, Gemini Pro, etc.')}
            required
          />
          <p className="text-xs text-muted-foreground">
            {t('Custom name shown in the model selector as "Provider Name/Model ID"')}
          </p>
        </div>

        <div className="space-y-1.5">
          <label className="text-sm font-medium">{t('Protocol')}</label>
          <div className="grid gap-2 sm:grid-cols-3">
            {PROTOCOLS.map((p) => (
              <button
                key={p.value}
                type="button"
                onClick={() => setProtocol(p.value)}
                className={cn(
                  'rounded-xl border p-3 text-left transition-all',
                  protocol === p.value
                    ? 'border-primary bg-primary/5'
                    : 'hover:bg-accent/50'
                )}
              >
                <span className="text-sm font-medium">{p.label}</span>
                <p className="mt-1 text-xs text-muted-foreground">{p.description}</p>
              </button>
            ))}
          </div>
        </div>

        <div className="space-y-1.5">
          <label className="text-sm font-medium">{t('Endpoint URL')}</label>
          <Input
            value={endpoint}
            onChange={(e) => setEndpoint(e.target.value)}
            placeholder={
              protocol === 'gemini'
                ? 'https://generativelanguage.googleapis.com/v1beta'
                : 'https://api.openai.com/v1'
            }
            required
          />
          <p className="text-xs text-muted-foreground">
            {useFullEndpoint ? t('The exact endpoint will be used without appending a path.') : t('Base URL of the API. The system will append the appropriate path automatically.')}
          </p>
          <label className="flex cursor-pointer items-center gap-2 text-sm">
            <input type="checkbox" checked={useFullEndpoint} onChange={(e) => setUseFullEndpoint(e.target.checked)} />
            <span>{t('Use full Endpoint address')}</span>
          </label>
        </div>

        <div className="space-y-1.5">
          <label className="text-sm font-medium">
            {t('API Key')} {isEdit && <span className="text-muted-foreground">({t('leave empty to keep current')})</span>}
          </label>
          <div className="relative">
            <Input type={showApiKey ? 'text' : 'password'} value={apiKey} onChange={(e) => setApiKey(e.target.value)} placeholder={t('sk-... or API key')} required={!isEdit} className="pr-10" />
            <button type="button" className="absolute right-2 top-1/2 -translate-y-1/2 p-1 text-muted-foreground hover:text-foreground" onClick={() => setShowApiKey((value) => !value)} title={t(showApiKey ? 'Hide API Key' : 'Show API Key')}>
              {showApiKey ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
            </button>
          </div>
        </div>

        <div className="space-y-3 rounded-xl border p-4">
            <div className="flex flex-col items-stretch justify-between gap-3 sm:flex-row sm:items-start">
              <div>
                <label className="text-sm font-medium">{t('Models')}</label>
                <p className="text-xs text-muted-foreground">{t('Add at least one model before saving the provider.')} ({models.length}/10)</p>
              </div>
              <Button type="button" variant="outline" size="sm" onClick={handleDiscoverModels} disabled={fetchingModels || !endpoint.trim()}>
                {fetchingModels ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <RefreshCw className="h-3.5 w-3.5" />}
                {t('Fetch Model List')}
              </Button>
            </div>
            <div className="flex flex-col gap-2 sm:flex-row">
              <Input
                value={newModelId}
                onChange={(e) => setNewModelId(e.target.value)}
                placeholder={t('Enter model ID (e.g. dall-e-3, imagen-3.0)')}
                onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); addDraftModel() } }}
                disabled={models.length >= 10}
              />
              <Button type="button" variant="outline" onClick={addDraftModel} disabled={!newModelId.trim() || models.length >= 10}>
                <Plus className="h-4 w-4" />{t('Add')}
              </Button>
            </div>
            {models.length > 0 && <div className="space-y-1">{models.map((model) => (
              <div key={model} className="rounded-lg border px-3 py-2">
                <div className="flex flex-col justify-between gap-2 sm:flex-row sm:items-center"><span className="break-all font-mono text-xs">{model}</span>
                <div className="flex items-center gap-1"><Button type="button" variant="outline" size="sm" onClick={() => setConfiguredModel(configuredModel === model ? null : model)}>
                  <Settings className="h-3.5 w-3.5" />{t('Configure')}
                </Button><Button type="button" variant="outline" size="sm" onClick={() => handleTestModel(model)} disabled={testingModel !== null || !endpoint.trim() || (!apiKey && !provider?.has_api_key)}>
                  {testingModel === model ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Zap className="h-3.5 w-3.5" />}{t('Test')}
                </Button><Button type="button" variant="ghost" size="icon" onClick={() => { setModels((current) => current.filter((item) => item !== model)); setModelCapabilities((current) => { const next = { ...current }; delete next[model]; return next }); setModelTestResults((current) => { const next = { ...current }; delete next[model]; return next }) }}>
                  <X className="h-4 w-4" />
                </Button></div></div>
                {configuredModel === model && <div className="mt-2 space-y-2 rounded-lg border bg-muted/20 p-3 text-xs text-muted-foreground">
                  <p className="font-medium text-foreground">{t('Model Capabilities')}</p>
                  <label className="flex items-center gap-1.5"><input type="checkbox" checked={modelCapabilities[model]?.web_search || false} onChange={(e) => setModelCapabilities((current) => ({ ...current, [model]: { ...current[model], web_search: e.target.checked, sequential_image_generation: current[model]?.sequential_image_generation || false } }))} />{t('Supports web search')}</label>
                  <label className="flex items-center gap-1.5"><input type="checkbox" checked={modelCapabilities[model]?.sequential_image_generation || false} onChange={(e) => setModelCapabilities((current) => ({ ...current, [model]: { ...current[model], web_search: current[model]?.web_search || false, sequential_image_generation: e.target.checked } }))} />{t('Supports one-to-many image generation')}</label>
                  {isAdmin && !accessControl.server_wide && <AccessSelectors users={users} value={accessControl.models[model] || { user_ids: [], groups: [] }} onChange={(grant) => setAccessControl((current) => ({ ...current, models: { ...current.models, [model]: grant } }))} />}
                </div>}
                {modelTestResults[model] && <div className={cn('mt-2 flex items-start gap-1.5 rounded-md p-2 text-xs', modelTestResults[model].ok ? 'bg-emerald-500/10 text-emerald-700 dark:text-emerald-300' : 'bg-destructive/10 text-destructive')}>
                  {modelTestResults[model].ok ? <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0" /> : <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" />}<span>{modelTestResults[model].message}</span>
                </div>}
              </div>
            ))}</div>}
          </div>

        {models.length > 0 && <p className="text-xs text-muted-foreground">{t('Model tests use the provider model-list API and do not generate images or incur image-generation charges.')}</p>}

        {isAdmin && <div className="space-y-3 rounded-xl border p-4">
          <div><p className="text-sm font-medium">{t('Authorization')}</p><p className="text-xs text-muted-foreground">{t('Provider grants apply to every model; model grants are additive and automatically expose the parent provider.')}</p></div>
          <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={accessControl.server_wide} onChange={(e) => setAccessControl((current) => ({ ...current, server_wide: e.target.checked }))} />{t('Available to the entire server')}</label>
          {!accessControl.server_wide && <AccessSelectors users={users} value={accessControl} onChange={(grant) => setAccessControl((current) => ({ ...current, ...grant }))} />}
        </div>}

        {error && (
          <div className="rounded-xl border border-destructive/30 bg-destructive/5 p-3 text-xs text-destructive">
            {error}
          </div>
        )}

        <div className="flex flex-col gap-2 sm:flex-row">
          <Button type="submit" disabled={busy || models.length === 0}>
            {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />}
            {isEdit ? t('Save Changes') : t('Add Provider')}
          </Button>
          <Button type="button" variant="ghost" onClick={onBack}>
            {t('Cancel')}
          </Button>
        </div>
      </form>

      {modelDialogOpen && (
        <div className="fixed inset-0 z-50 grid place-items-center bg-black/50 p-4" onMouseDown={() => setModelDialogOpen(false)}>
          <div className="flex max-h-[calc(100dvh-1rem)] w-full max-w-2xl flex-col rounded-2xl border bg-card shadow-2xl sm:max-h-[80vh]" onMouseDown={(e) => e.stopPropagation()}>
            <div className="flex items-center justify-between border-b p-4">
              <div><h3 className="font-semibold">{t('Available Models')}</h3><p className="text-xs text-muted-foreground">{availableModels.length} {t('models found')}</p></div>
              <Button type="button" variant="ghost" size="icon" onClick={() => setModelDialogOpen(false)}><X className="h-4 w-4" /></Button>
            </div>
            <div className="p-4">
              <div className="relative"><Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" /><Input className="pl-9" value={modelSearch} onChange={(e) => setModelSearch(e.target.value)} placeholder={t('Search available models...')} /></div>
            </div>
            <div className="min-h-0 flex-1 overflow-auto border-y">
              {availableModels.filter((model) => model.toLowerCase().includes(modelSearch.toLowerCase())).map((model) => {
                const alreadyAdded = models.includes(model)
                const checked = alreadyAdded || selectedAvailable.includes(model)
                return <label key={model} className="flex cursor-pointer items-center gap-3 border-b px-4 py-3 last:border-0 hover:bg-accent/30">
                  <input type="checkbox" checked={checked} disabled={alreadyAdded || (!checked && models.length + selectedAvailable.length >= 10)} onChange={() => setSelectedAvailable((current) => current.includes(model) ? current.filter((item) => item !== model) : [...current, model])} />
                  <span className="min-w-0 flex-1 truncate font-mono text-xs">{model}</span>
                  {alreadyAdded && <Badge variant="outline">{t('Added')}</Badge>}
                </label>
              })}
            </div>
            <div className="flex justify-end gap-2 p-4">
              <Button type="button" variant="ghost" onClick={() => setModelDialogOpen(false)}>{t('Cancel')}</Button>
              <Button type="button" onClick={addSelectedModels} disabled={selectedAvailable.length === 0}>{t('Add Selected')} ({selectedAvailable.length})</Button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

function AccessSelectors({ users, value, onChange }: {
  users: User[]
  value: { user_ids: string[]; groups: string[] }
  onChange: (value: { user_ids: string[]; groups: string[] }) => void
}) {
  const { t } = useLanguage()
  const groups = Array.from(new Set(users.map((user) => user.group).filter(Boolean))).sort()
  const toggle = (items: string[], item: string) => items.includes(item) ? items.filter((value) => value !== item) : [...items, item]
  return <div className="grid gap-3 border-t pt-3 md:grid-cols-2">
    <div className="space-y-1"><p className="font-medium">{t('Users')}</p><div className="max-h-32 space-y-1 overflow-auto rounded-lg border p-2">
      {users.map((user) => <label key={user.user_id} className="flex items-center gap-2"><input type="checkbox" checked={value.user_ids.includes(user.user_id)} onChange={() => onChange({ ...value, user_ids: toggle(value.user_ids, user.user_id) })} /><span className="truncate">{user.nickname || user.email}</span></label>)}
    </div></div>
    <div className="space-y-1"><p className="font-medium">{t('User Groups')}</p><div className="max-h-32 space-y-1 overflow-auto rounded-lg border p-2">
      {groups.length ? groups.map((group) => <label key={group} className="flex items-center gap-2"><input type="checkbox" checked={value.groups.includes(group)} onChange={() => onChange({ ...value, groups: toggle(value.groups, group) })} /><span className="truncate">{group}</span></label>) : <p className="text-muted-foreground">{t('No user groups')}</p>}
    </div></div>
  </div>
}

// ==================== Model Manager ====================

function ModelManager({
  provider,
  onBack,
}: {
  provider: ProviderSummary
  onBack: () => void
}) {
  const { t } = useLanguage()
  const [models, setModels] = useState<string[]>(provider.models)
  const [newModelId, setNewModelId] = useState('')
  const [availableModels, setAvailableModels] = useState<string[]>([])
  const [fetching, setFetching] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [searchTerm, setSearchTerm] = useState('')
  const [supportsWebSearch, setSupportsWebSearch] = useState(false)
  const [supportsSequentialImages, setSupportsSequentialImages] = useState(false)

  const filteredAvailable = availableModels.filter(
    (m) => m.toLowerCase().includes(searchTerm.toLowerCase()) && !models.includes(m)
  )

  async function handleFetchModels() {
    setFetching(true)
    setError(null)
    try {
      const result = await fetchAvailableModels(provider.provider_id)
      setAvailableModels(result)
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : String(err))
    } finally {
      setFetching(false)
    }
  }

  async function handleAddModel(modelId: string) {
    if (!modelId.trim()) return
    setBusy(true)
    setError(null)
    try {
      await addModel(provider.provider_id, modelId, {
        web_search: supportsWebSearch,
        sequential_image_generation: supportsSequentialImages,
      })
      setModels((prev) => [...prev, modelId])
      setNewModelId('')
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : String(err))
    } finally {
      setBusy(false)
    }
  }

  async function handleRemoveModel(modelId: string) {
    setBusy(true)
    try {
      await removeModel(provider.provider_id, modelId)
      setModels((prev) => prev.filter((m) => m !== modelId))
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : String(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="space-y-4">
      <Button variant="ghost" size="sm" onClick={onBack}>
        <ArrowLeft className="h-4 w-4" />
        {t('Back')}
      </Button>

      <div className="flex items-center justify-between">
        <div>
          <h3 className="font-semibold">{provider.name}</h3>
          <p className="text-xs text-muted-foreground">
            {t('Manage models for this provider')} ({models.length}/10)
          </p>
        </div>
        <Badge variant="outline">{provider.protocol}</Badge>
      </div>

      {/* Manual add */}
      <div className="flex flex-wrap gap-4 rounded-lg border bg-muted/20 p-3 text-xs text-muted-foreground">
        <span className="font-medium text-foreground">{t('Capabilities for the model being added')}:</span>
        <label className="flex items-center gap-1.5"><input type="checkbox" checked={supportsWebSearch} onChange={(e) => setSupportsWebSearch(e.target.checked)} />{t('Supports web search')}</label>
        <label className="flex items-center gap-1.5"><input type="checkbox" checked={supportsSequentialImages} onChange={(e) => setSupportsSequentialImages(e.target.checked)} />{t('Supports one-to-many image generation')}</label>
      </div>
      <div className="flex gap-2">
        <Input
          value={newModelId}
          onChange={(e) => setNewModelId(e.target.value)}
          placeholder={t('Enter model ID (e.g. dall-e-3, imagen-3.0)')}
          onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); handleAddModel(newModelId) } }}
          disabled={models.length >= 10}
        />
        <Button
          onClick={() => handleAddModel(newModelId)}
          disabled={busy || !newModelId.trim() || models.length >= 10}
        >
          <Plus className="h-4 w-4" />
          {t('Add')}
        </Button>
      </div>

      {/* Auto-fetch */}
      <div className="flex items-center gap-2">
        <Button variant="outline" size="sm" onClick={handleFetchModels} disabled={fetching}>
          {fetching ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <RefreshCw className="h-3.5 w-3.5" />}
          {t('Fetch Available Models')}
        </Button>
        {availableModels.length > 0 && (
          <span className="text-xs text-muted-foreground">
            {availableModels.length} {t('models found')}
          </span>
        )}
      </div>

      {/* Search + available models */}
      {availableModels.length > 0 && (
        <div className="space-y-2">
          <div className="relative">
            <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
            <Input
              className="pl-9"
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              placeholder={t('Search available models...')}
            />
          </div>
          <div className="max-h-48 overflow-auto rounded-xl border">
            {filteredAvailable.length === 0 ? (
              <p className="p-3 text-center text-xs text-muted-foreground">{t('No matching models')}</p>
            ) : (
              filteredAvailable.slice(0, 50).map((m) => (
                <div
                  key={m}
                  className="flex items-center justify-between border-b px-3 py-2 last:border-0 hover:bg-accent/30"
                >
                  <span className="truncate font-mono text-xs">{m}</span>
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() => handleAddModel(m)}
                    disabled={models.length >= 10 || busy}
                  >
                    <Plus className="h-3.5 w-3.5" />
                  </Button>
                </div>
              ))
            )}
          </div>
        </div>
      )}

      {error && (
        <div className="rounded-xl border border-destructive/30 bg-destructive/5 p-3 text-xs text-destructive">
          {error}
        </div>
      )}

      {/* Current models */}
      <div className="space-y-2">
        <h4 className="text-sm font-medium">{t('Added Models')}</h4>
        {models.length === 0 ? (
          <p className="rounded-xl border-2 border-dashed p-4 text-center text-xs text-muted-foreground">
            {t('No models added yet. Add models manually or fetch from the provider.')}
          </p>
        ) : (
          <div className="space-y-1">
            {models.map((m) => (
              <div
                key={m}
                className="flex items-center justify-between rounded-lg border px-3 py-2"
              >
                <span className="font-mono text-sm">
                  {provider.name}/{m}
                </span>
                <Button
                  variant="ghost"
                  size="icon"
                  onClick={() => handleRemoveModel(m)}
                  disabled={busy}
                  title={t('Remove')}
                >
                  <Trash2 className="h-4 w-4 text-destructive" />
                </Button>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
