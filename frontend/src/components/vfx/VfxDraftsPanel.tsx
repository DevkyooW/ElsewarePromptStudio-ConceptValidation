import { FormEvent, useCallback, useEffect, useRef, useState } from 'react'
import { Check, Loader2, RefreshCw, Sparkles, Trash2, WandSparkles, X } from 'lucide-react'
import { Button } from '@/components/ui/Button'
import { Badge } from '@/components/ui/Badge'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/Card'
import { Input } from '@/components/ui/Input'
import { Textarea } from '@/components/ui/Textarea'
import { Switch } from '@/components/ui/Switch'
import { useLanguage } from '@/i18n/LanguageProvider'
import type { VfxReference } from '@/api/projects'
import {
  confirmVfxDraftImage,
  createVfxDraft,
  deleteVfxDraft,
  discardVfxDraftImage,
  fetchDraftImageBlob,
  generateVfxDraft,
  listVfxDrafts,
  updateVfxDraft,
  vfxDraftImagegenStatus,
  type ImageGenStatus,
  type VfxDraft,
} from '@/api/vfxDrafts'
import type { AllModelEntry } from '@/api/imagegenHub'

interface Props {
  projectId: string
  canWrite: boolean
  references: VfxReference[]
  onReferencesChanged: () => void
  onError: (message: string) => void
}

function DraftImage({ projectId, draftId, imageId }: { projectId: string; draftId: string; imageId: string }) {
  const [url, setUrl] = useState<string | null>(null)
  useEffect(() => {
    let active = true
    let objectUrl = ''
    fetchDraftImageBlob(projectId, draftId, imageId)
      .then((blob) => { if (active) { objectUrl = URL.createObjectURL(blob); setUrl(objectUrl) } })
      .catch(() => undefined)
    return () => { active = false; if (objectUrl) URL.revokeObjectURL(objectUrl) }
  }, [projectId, draftId, imageId])
  return url ? <img src={url} alt="" className="h-40 w-full rounded-xl object-cover" /> : <div className="grid h-40 w-full place-items-center rounded-xl bg-muted text-xs text-muted-foreground">...</div>
}

function ConfirmForm({ onSubmit, onCancel, busy }: { onSubmit: (name: string, description: string, fxFamily: string, category: string) => void; onCancel: () => void; busy: boolean }) {
  const { t } = useLanguage()
  const [name, setName] = useState('')
  const [description, setDescription] = useState('')
  const [fxFamily, setFxFamily] = useState('')
  const [category, setCategory] = useState('custom')
  return (
    <form
      className="mt-3 space-y-2 rounded-xl border p-3"
      onSubmit={(event: FormEvent) => { event.preventDefault(); if (name.trim()) onSubmit(name, description, fxFamily, category) }}
    >
      <p className="text-xs font-semibold">{t('Confirm into VFX library')}</p>
      <Input required autoFocus placeholder={t('Reference name')} value={name} onChange={(event) => setName(event.target.value)} />
      <Textarea placeholder={t('Description shown to agents')} value={description} onChange={(event) => setDescription(event.target.value)} className="min-h-20" />
      <div className="grid grid-cols-2 gap-2">
        <Input placeholder={t('FX family tag')} value={fxFamily} onChange={(event) => setFxFamily(event.target.value)} />
        <Input placeholder={t('Category')} value={category} onChange={(event) => setCategory(event.target.value)} />
      </div>
      <div className="flex justify-end gap-2">
        <Button type="button" variant="ghost" size="sm" onClick={onCancel} disabled={busy}><X className="h-3.5 w-3.5" />{t('Cancel')}</Button>
        <Button size="sm" disabled={busy || !name.trim()}><Check className="h-3.5 w-3.5" />{t('Confirm')}</Button>
      </div>
    </form>
  )
}

export function VfxDraftsPanel({ projectId, canWrite, references, onReferencesChanged, onError }: Props) {
  const { t } = useLanguage()
  const [drafts, setDrafts] = useState<VfxDraft[]>([])
  const [status, setStatus] = useState<ImageGenStatus | null>(null)
  const [prompt, setPrompt] = useState('')
  const [title, setTitle] = useState('')
  const [selectedReferences, setSelectedReferences] = useState<string[]>([])
  const [imagesPerRequest, setImagesPerRequest] = useState(1)
  const [autoGenerate, setAutoGenerate] = useState(true)
  const [selectedModel, setSelectedModel] = useState<AllModelEntry | null>(null)
  const [imageSize, setImageSize] = useState('2K')
  const [useResolutionTier, setUseResolutionTier] = useState(true)
  const [enableWebSearch, setEnableWebSearch] = useState(false)
  const [sequentialImages, setSequentialImages] = useState(false)
  const [busy, setBusy] = useState(false)
  const [confirmTarget, setConfirmTarget] = useState<{ draftId: string; imageId: string } | null>(null)
  const pollRef = useRef<number | null>(null)

  const load = useCallback(async () => {
    try { setDrafts(await listVfxDrafts(projectId)) } catch { /* keep last known list */ }
  }, [projectId])

  useEffect(() => {
    load()
    vfxDraftImagegenStatus(projectId).then((next) => { setStatus(next); setSelectedModel((current) => current || next.models[0] || null) }).catch(() => setStatus(null))
  }, [projectId, load])

  useEffect(() => {
    if (pollRef.current) window.clearInterval(pollRef.current)
    if (drafts.some((draft) => draft.status === 'generating')) {
      pollRef.current = window.setInterval(load, 4000)
    }
    return () => { if (pollRef.current) window.clearInterval(pollRef.current) }
  }, [drafts, load])

  function toggleReference(referenceId: string) {
    setSelectedReferences((current) =>
      current.includes(referenceId) ? current.filter((id) => id !== referenceId) : current.length >= 4 ? current : [...current, referenceId]
    )
  }

  async function submit(event: FormEvent) {
    event.preventDefault()
    if (!prompt.trim() || !selectedModel) return
    setBusy(true)
    try {
      await createVfxDraft(projectId, {
        prompt: prompt.trim(),
        title: title.trim(),
        reference_ids: selectedReferences,
        images_per_request: imagesPerRequest,
        auto_generate: autoGenerate,
        provider_id: selectedModel!.provider_id,
        model_id: selectedModel!.model_id,
        size: imageSize,
        enable_web_search: enableWebSearch,
        sequential_image_generation: sequentialImages,
      })
      setPrompt(''); setTitle(''); setSelectedReferences([])
      await load()
    } catch (error: any) {
      onError(error.response?.data?.detail || t('Unable to create image draft'))
    } finally {
      setBusy(false)
    }
  }

  async function regenerate(draft: VfxDraft) {
    setBusy(true)
    try { await generateVfxDraft(projectId, draft.draft_id); await load() }
    catch (error: any) { onError(error.response?.data?.detail || t('Unable to start generation')) }
    finally { setBusy(false) }
  }

  async function toggleAuto(draft: VfxDraft) {
    try { await updateVfxDraft(projectId, draft.draft_id, { auto_generate: !draft.auto_generate }); await load() }
    catch (error: any) { onError(error.response?.data?.detail || t('Unable to update draft')) }
  }

  async function removeDraft(draft: VfxDraft) {
    try { await deleteVfxDraft(projectId, draft.draft_id); await load() }
    catch (error: any) { onError(error.response?.data?.detail || t('Unable to delete draft')) }
  }

  async function discardImage(draft: VfxDraft, imageId: string) {
    try { await discardVfxDraftImage(projectId, draft.draft_id, imageId); await load() }
    catch (error: any) { onError(error.response?.data?.detail || t('Unable to discard image')) }
  }

  async function confirmImage(draftId: string, imageId: string, name: string, description: string, fxFamily: string, category: string) {
    setBusy(true)
    try {
      await confirmVfxDraftImage(projectId, draftId, imageId, { name, description, fx_family: fxFamily, category })
      setConfirmTarget(null)
      onReferencesChanged()
      await load()
    } catch (error: any) {
      onError(error.response?.data?.detail || t('Unable to confirm image'))
    } finally {
      setBusy(false)
    }
  }

  const configured = status?.configured ?? false

  return (
    <Card>
      <CardHeader>
        <CardTitle>{t('Image generation drafts')}</CardTitle>
        <p className="text-xs text-muted-foreground">{t('Generate VFX images with a third-party image model. Drafts run in the background; confirm the results into the reference library whenever you are ready.')}</p>
        {status && (
          <p className="text-xs text-muted-foreground">
            {configured
              ? `${status.models.length} ${t('models')}`
              : t('No image model configured yet.')}
          </p>
        )}
      </CardHeader>
      <CardContent className="space-y-4">
        {canWrite && (
          <form className="space-y-3" onSubmit={submit}>
            <div className="grid gap-3 md:grid-cols-[1fr_220px]">
              <Textarea required placeholder={t('Describe the VFX to generate, e.g. electric burst with cyan core...')} value={prompt} onChange={(event) => setPrompt(event.target.value)} className="min-h-24" />
              <div className="space-y-2">
                <Input placeholder={t('Draft title (optional)')} value={title} onChange={(event) => setTitle(event.target.value)} />
                <select className="h-9 w-full rounded-lg border bg-background px-2 text-sm" value={selectedModel ? `${selectedModel.provider_id}/${selectedModel.model_id}` : ''} onChange={(event) => { const model = status?.models.find((item) => `${item.provider_id}/${item.model_id}` === event.target.value) || null; setSelectedModel(model); setEnableWebSearch(false); setSequentialImages(false) }}>
                  <option value="">{t('Select a model')}</option>
                  {status?.models.map((model) => <option key={`${model.provider_id}/${model.model_id}`} value={`${model.provider_id}/${model.model_id}`}>{model.display}</option>)}
                </select>
                <div className="flex items-center justify-between gap-2 text-xs"><span>{useResolutionTier ? t('Resolution tier mode') : t('Exact resolution mode')}</span><Switch className="scale-90" checked={useResolutionTier} onCheckedChange={(checked) => { setUseResolutionTier(checked); setImageSize(checked ? '2K' : '1024x1024') }} aria-label={t('Resolution tier mode')} /></div>
                <select className="h-9 w-full rounded-lg border bg-background px-2 text-sm" value={imageSize} onChange={(event) => setImageSize(event.target.value)}>
                  {(useResolutionTier ? ['1K', '1.5K', '2K'] : ['1024x1024', '1536x1024', '1024x1536', '2048x2048']).map((size) => <option key={size} value={size}>{size}</option>)}
                </select>
                <label className="flex items-center gap-2 text-xs text-muted-foreground">
                  {t('Images per request')}
                  <select className="h-8 rounded-lg border bg-background px-2 text-sm" value={imagesPerRequest} onChange={(event) => setImagesPerRequest(Number(event.target.value))}>
                    {[1, 2, 3, 4].map((count) => <option key={count} value={count}>{count}</option>)}
                  </select>
                </label>
                <Button type="button" variant={autoGenerate ? 'default' : 'outline'} size="sm" onClick={() => setAutoGenerate((current) => !current)}>
                  <Sparkles className="h-3.5 w-3.5" />{autoGenerate ? t('Auto-generate on create') : t('Create without generating')}
                </Button>
                {selectedModel?.supports_web_search && <label className="flex items-center gap-2 text-xs"><input type="checkbox" checked={enableWebSearch} onChange={(event) => setEnableWebSearch(event.target.checked)} />{t('Enable web search')}</label>}
                {selectedModel?.supports_sequential_images && selectedReferences.length === 1 && <label className="flex items-center gap-2 text-xs"><input type="checkbox" checked={sequentialImages} onChange={(event) => setSequentialImages(event.target.checked)} />{t('One image to multiple images')}</label>}
              </div>
            </div>
            {references.length > 0 && (
              <div className="space-y-1">
                <p className="text-xs text-muted-foreground">{t('Optional reference images (up to 4)')}</p>
                <div className="flex flex-wrap gap-2">
                  {references.map((reference) => {
                    const active = selectedReferences.includes(reference.reference_id)
                    return (
                      <button
                        type="button"
                        key={reference.reference_id}
                        onClick={() => toggleReference(reference.reference_id)}
                        className={`rounded-lg border px-2 py-1 text-xs transition-colors ${active ? 'border-primary bg-accent text-primary' : 'text-muted-foreground hover:bg-accent'}`}
                      >
                        {reference.name}
                      </button>
                    )
                  })}
                </div>
              </div>
            )}
            <Button disabled={busy || !prompt.trim() || !configured || !selectedModel}><WandSparkles className="h-4 w-4" />{t('Create draft')}</Button>
            {!configured && <p className="text-xs text-destructive">{t('Configure an image model connection before generating.')}</p>}
          </form>
        )}
        {drafts.length === 0 ? (
          <p className="py-8 text-center text-sm text-muted-foreground">{t('No drafts yet.')}</p>
        ) : (
          <div className="space-y-4">
            {drafts.map((draft) => (
              <div className="rounded-xl border p-3" key={draft.draft_id}>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-sm font-semibold">{draft.title || draft.prompt.slice(0, 48)}</span>
                  {draft.status === 'generating' && <Badge variant="secondary"><Loader2 className="h-3 w-3 animate-spin" />{t('Generating')}</Badge>}
                  {draft.status === 'completed' && <Badge variant="secondary">{t('Completed')}</Badge>}
                  {draft.status === 'failed' && <Badge variant="destructive">{t('Failed')}</Badge>}
                  {draft.status === 'draft' && <Badge variant="outline">{t('Idle')}</Badge>}
                  <span className="flex-1" />
                  {canWrite && (
                    <>
                      <Button variant={draft.auto_generate ? 'default' : 'outline'} size="sm" onClick={() => toggleAuto(draft)} disabled={busy}>
                        <Sparkles className="h-3.5 w-3.5" />{draft.auto_generate ? t('Auto on') : t('Auto off')}
                      </Button>
                      <Button variant="outline" size="sm" onClick={() => regenerate(draft)} disabled={busy || draft.status === 'generating' || !configured}>
                        <RefreshCw className="h-3.5 w-3.5" />{t('Generate')}
                      </Button>
                      <Button variant="ghost" size="icon" onClick={() => removeDraft(draft)} disabled={busy} aria-label={t('Delete draft')}>
                        <Trash2 className="h-3.5 w-3.5" />
                      </Button>
                    </>
                  )}
                </div>
                <p className="mt-2 whitespace-pre-wrap text-xs leading-5 text-muted-foreground">{draft.prompt}</p>
                {draft.error && <p className="mt-1 text-xs text-destructive">{draft.error}</p>}
                {draft.images.length > 0 && (
                  <div className="mt-3 grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
                    {draft.images.map((image) => (
                      <div className="rounded-xl border p-2" key={image.image_id}>
                        <DraftImage projectId={projectId} draftId={draft.draft_id} imageId={image.image_id} />
                        {image.confirmed ? (
                          <p className="mt-2 flex items-center gap-1 text-xs text-primary"><Check className="h-3.5 w-3.5" />{t('In library')}</p>
                        ) : canWrite ? (
                          <div className="mt-2 flex gap-2">
                            <Button size="sm" className="flex-1" onClick={() => setConfirmTarget({ draftId: draft.draft_id, imageId: image.image_id })} disabled={busy}>
                              <Check className="h-3.5 w-3.5" />{t('Confirm')}
                            </Button>
                            <Button variant="ghost" size="icon" onClick={() => discardImage(draft, image.image_id)} disabled={busy} aria-label={t('Discard image')}>
                              <X className="h-3.5 w-3.5" />
                            </Button>
                          </div>
                        ) : null}
                        {confirmTarget?.draftId === draft.draft_id && confirmTarget.imageId === image.image_id && (
                          <ConfirmForm
                            busy={busy}
                            onCancel={() => setConfirmTarget(null)}
                            onSubmit={(name, description, fxFamily, category) => confirmImage(draft.draft_id, image.image_id, name, description, fxFamily, category)}
                          />
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </CardContent>
    </Card>
  )
}
