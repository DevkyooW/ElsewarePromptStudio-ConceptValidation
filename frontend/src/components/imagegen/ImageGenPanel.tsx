import { FormEvent, useCallback, useEffect, useRef, useState } from 'react'
import {
  Download,
  Eraser,
  ImagePlus,
  Loader2,
  Sparkles,
  Trash2,
  Upload,
  X,
  ZoomIn,
} from 'lucide-react'
import { Button } from '@/components/ui/Button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/Card'
import { Input } from '@/components/ui/Input'
import { Textarea } from '@/components/ui/Textarea'
import { Switch } from '@/components/ui/Switch'
import { Badge } from '@/components/ui/Badge'
import { useLanguage } from '@/i18n/LanguageProvider'
import { useImageGenStore, type GenMode } from '@/stores/imagegenStore'
import {
  fetchGeneratedImageBlob,
  generateImages,
  generateMultiImages,
  generateMultiWithReferences,
  generateWithReferences,
  getAllConfiguredModels,
  type MultiImageTaskSubmission,
} from '@/api/imagegenHub'
import { listImageTasks } from '@/api/imageTasks'
import { applyForImageQuota, getMyImageQuota, type ImageQuotaApplication, type ImageQuotaStatus } from '@/api/imageQuotas'
import { cn } from '@/lib/utils'
import { useAuthStore } from '@/stores/authStore'
import { ImageModelPicker } from './ImageModelPicker'

type AspectRatio = '1:1' | '4:3' | '3:4' | '16:9' | '9:16' | '3:2' | '2:3' | '21:9'

const ASPECT_RATIOS: AspectRatio[] = ['1:1', '4:3', '3:4', '16:9', '9:16', '3:2', '2:3', '21:9']
const ARK_SIZES: Record<AspectRatio, string[]> = {
  '1:1': ['1024x1024', '2048x2048'],
  '4:3': ['1152x864', '2368x1776'],
  '3:4': ['864x1152', '1776x2368'],
  '16:9': ['1424x800', '2816x1584'],
  '9:16': ['800x1424', '1584x2816'],
  '3:2': ['1248x832', '2496x1664'],
  '2:3': ['832x1248', '1664x2496'],
  '21:9': ['1568x672', '3136x1344'],
}
const GENERIC_SIZES: Record<AspectRatio, string[]> = {
  '1:1': ['1024x1024', '1536x1536', '2048x2048'],
  '4:3': ['1280x960', '1536x1152', '2048x1536'],
  '3:4': ['960x1280', '1152x1536', '1536x2048'],
  '16:9': ['1280x720', '1920x1080'],
  '9:16': ['720x1280', '1080x1920'],
  '3:2': ['1536x1024', '2048x1365'],
  '2:3': ['1024x1536', '1365x2048'],
  '21:9': ['1792x768', '2520x1080'],
}

function pixelArea(size: string): number {
  const [width, height] = size.split('x').map(Number)
  return width * height
}

function getRequestErrorMessage(error: unknown): string {
  if (typeof error === 'object' && error !== null && 'response' in error) {
    const response = (error as { response?: { data?: { detail?: unknown } } }).response
    const detail = response?.data?.detail
    if (typeof detail === 'string' && detail.trim()) return detail
    if (detail !== undefined) return JSON.stringify(detail)
  }
  return error instanceof Error ? error.message : String(error)
}

interface Props {
  onRefresh: () => void
}

export function ImageGenPanel({ onRefresh }: Props) {
  const { t } = useLanguage()
  const userId = useAuthStore((state) => state.user?.user_id)
  const {
    mode, setMode,
    selectedModel, setSelectedModel,
    prompt, setPrompt,
    negativePrompt, setNegativePrompt,
    referenceFiles, addReferenceFile, removeReferenceFile, setReferenceFiles,
    imageSize, setImageSize,
    imageCount, setImageCount,
    isGenerating, setIsGenerating,
    generatedImages, appendGeneratedImages, setGeneratedImages,
    error, setError,
    allModels, setAllModels,
  } = useImageGenStore()

  const fileInputRef = useRef<HTMLInputElement>(null)
  const [previewUrls, setPreviewUrls] = useState<string[]>([])
  const [zoomImage, setZoomImage] = useState<string | null>(null)
  const [enableWebSearch, setEnableWebSearch] = useState(false)
  const [sequentialImageGeneration, setSequentialImageGeneration] = useState(false)
  const [aspectRatio, setAspectRatio] = useState<AspectRatio>('1:1')
  const [useResolutionTier, setUseResolutionTier] = useState(true)
  const [resolutionTier, setResolutionTier] = useState('2K')
  const [submittedTaskIds, setSubmittedTaskIds] = useState<string[]>([])
  const [submissionNotice, setSubmissionNotice] = useState('')
  const [multiModel, setMultiModel] = useState(false)
  const [selectedModels, setSelectedModels] = useState<typeof allModels>([])
  const [quota, setQuota] = useState<ImageQuotaStatus | null>(null)
  const [pendingQuotaApplication, setPendingQuotaApplication] = useState<ImageQuotaApplication | null>(null)
  const [quotaDialogOpen, setQuotaDialogOpen] = useState(false)
  const [requestedQuota, setRequestedQuota] = useState(10)
  const [quotaApplicationError, setQuotaApplicationError] = useState('')

  const sizesByRatio = selectedModel?.preset === 'volcengine-ark' ? ARK_SIZES : GENERIC_SIZES
  const availableSizes = sizesByRatio[aspectRatio]
  const requestedSize = useResolutionTier ? resolutionTier : imageSize
  const activeModels = multiModel ? selectedModels : selectedModel ? [selectedModel] : []

  useEffect(() => {
    if (selectedModel && !selectedModels.some((model) => model.provider_id === selectedModel.provider_id && model.model_id === selectedModel.model_id)) {
      setSelectedModels((current) => [selectedModel, ...current].slice(0, 3))
    }
  }, [selectedModel])

  const handleAspectRatioChange = useCallback((ratio: AspectRatio) => {
    const currentArea = pixelArea(imageSize)
    const candidates = (selectedModel?.preset === 'volcengine-ark' ? ARK_SIZES : GENERIC_SIZES)[ratio]
    const nearest = candidates.reduce((best, candidate) => (
      Math.abs(pixelArea(candidate) - currentArea) < Math.abs(pixelArea(best) - currentArea) ? candidate : best
    ))
    setAspectRatio(ratio)
    setImageSize(nearest)
  }, [imageSize, selectedModel?.preset, setImageSize])

  useEffect(() => {
    if (!availableSizes.includes(imageSize)) handleAspectRatioChange(aspectRatio)
  }, [selectedModel?.preset])

  useEffect(() => {
    getAllConfiguredModels().then((models) => {
      setAllModels(models)
      if (!selectedModel && models.length) setSelectedModel(models[0])
    }).catch(() => {})
    getMyImageQuota().then(({ quota, pending_application }) => { setQuota(quota); setPendingQuotaApplication(pending_application) }).catch(() => {})
  }, [])

  useEffect(() => {
    const urls = referenceFiles.map((f) => URL.createObjectURL(f))
    setPreviewUrls(urls)
    return () => { urls.forEach((u) => URL.revokeObjectURL(u)) }
  }, [referenceFiles])

  useEffect(() => {
    if (submittedTaskIds.length === 0) return
    let active = true
    const poll = async () => {
      try {
        const tasks = await listImageTasks()
        if (!active) return
        const finished = tasks.filter((task) => submittedTaskIds.includes(task.task_id) && task.status === 'completed')
        finished.forEach((task) => appendGeneratedImages(task.outputs.map((item) => ({
          path: item.path,
          filename: item.name,
          media_type: item.media_type || 'image/png',
          size_bytes: item.size_bytes || 0,
          revised_prompt: item.revised_prompt || '',
        }))))
        const failed = tasks.find((task) => submittedTaskIds.includes(task.task_id) && task.status === 'failed')
        if (failed) setError(`${t('Task ID')}: ${failed.task_id} — ${failed.error || t('Generation failed')}`)
        const doneIds = new Set(tasks.filter((task) => submittedTaskIds.includes(task.task_id) && ['completed', 'failed'].includes(task.status)).map((task) => task.task_id))
        if (doneIds.size) setSubmittedTaskIds((ids) => ids.filter((id) => !doneIds.has(id)))
      } catch { /* Task center continues to retain the submitted job. */ }
    }
    poll()
    const timer = window.setInterval(poll, 4000)
    return () => { active = false; window.clearInterval(timer) }
  }, [submittedTaskIds, appendGeneratedImages, setError, t])

  const handleFileSelect = useCallback((e: React.ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(e.target.files || [])
    const remaining = 10 - referenceFiles.length
    const toAdd = files.slice(0, remaining)
    toAdd.forEach((f) => addReferenceFile(f))
    if (fileInputRef.current) fileInputRef.current.value = ''
  }, [referenceFiles.length, addReferenceFile])

  const handleGenerate = useCallback(async (e: FormEvent) => {
    e.preventDefault()
    if (!activeModels.length || !prompt.trim()) return
    if (sequentialImageGeneration && (mode !== 'img2img' || referenceFiles.length !== 1)) {
      setError(t('One-to-many generation requires exactly one reference image.'))
      return
    }

    setError(null)
    setIsGenerating(true)

    try {
      const modelRequests = activeModels.map((model) => ({ provider_id: model.provider_id, model_id: model.model_id, enable_web_search: enableWebSearch && model.supports_web_search, sequential_image_generation: sequentialImageGeneration && model.supports_sequential_images }))
      const submission = activeModels.length > 1
        ? mode === 'img2img' && referenceFiles.length > 0
          ? await generateMultiWithReferences(modelRequests, prompt, negativePrompt, requestedSize, imageCount, referenceFiles)
          : await generateMultiImages({ models: modelRequests, prompt, negative_prompt: negativePrompt, size: requestedSize, n: imageCount })
        : mode === 'img2img' && referenceFiles.length > 0
          ? await generateWithReferences(activeModels[0].provider_id, activeModels[0].model_id, prompt, negativePrompt, requestedSize, imageCount, referenceFiles, enableWebSearch && activeModels[0].supports_web_search, sequentialImageGeneration && activeModels[0].supports_sequential_images)
          : await generateImages({ provider_id: activeModels[0].provider_id, model_id: activeModels[0].model_id, prompt, negative_prompt: negativePrompt, size: requestedSize, n: imageCount, enable_web_search: enableWebSearch && activeModels[0].supports_web_search, sequential_image_generation: sequentialImageGeneration && activeModels[0].supports_sequential_images })
      const childIds = activeModels.length > 1 ? (submission as MultiImageTaskSubmission).child_task_ids : [submission.task_id]
      setSubmittedTaskIds((ids) => [...ids, ...childIds])
      sessionStorage.setItem('task-center-tab', 'image')
      const recentTaskKey = `submitted-image-task-ids:${userId || 'anonymous'}`
      const recentTaskIds = JSON.parse(sessionStorage.getItem(recentTaskKey) || '[]') as string[]
      const visibleIds = [submission.task_id, ...childIds]
      sessionStorage.setItem(recentTaskKey, JSON.stringify([...visibleIds, ...recentTaskIds.filter((id) => !visibleIds.includes(id))].slice(0, 25)))
      setSubmissionNotice(t('Task submitted successfully. Task ID: {id}', { id: submission.task_id }))
    } catch (err: unknown) {
      setError(getRequestErrorMessage(err))
    } finally {
      setIsGenerating(false)
    }
  }, [activeModels, prompt, negativePrompt, mode, referenceFiles, requestedSize, imageCount, enableWebSearch, sequentialImageGeneration, userId])

  const handleDownload = useCallback(async (filename: string) => {
    try {
      const blob = await fetchGeneratedImageBlob(filename)
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = filename
      a.click()
      URL.revokeObjectURL(url)
    } catch { /* ignore */ }
  }, [])

  const configured = allModels.length > 0
  return (
    <>
      <div className="grid gap-6 xl:grid-cols-[1fr_380px]">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Sparkles className="h-5 w-5 text-primary" />
              {t('Create Image')}
            </CardTitle>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleGenerate} className="space-y-5">
              <div className="rounded-xl border bg-muted/20 p-3">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div><p className="text-sm font-medium">{t('Image generation balance')}</p><p className="text-xs text-muted-foreground">{quota?.unlimited ? t('Unlimited') : quota?.rules.length ? quota.rules.map((rule) => `${t(rule.window)} ${rule.remaining}/${rule.limit}`).join(' · ') : '--'}</p></div>
                  <Button type="button" size="sm" variant="outline" disabled={Boolean(pendingQuotaApplication)} onClick={() => { setQuotaApplicationError(''); setQuotaDialogOpen(true) }}>{pendingQuotaApplication ? t('Application pending') : t('Apply for quota')}</Button>
                </div>
              </div>
              <div className="flex gap-1 rounded-xl border bg-muted/30 p-1">
                <button
                  type="button"
                  onClick={() => { setMode('text2img'); setSequentialImageGeneration(false); if (imageCount > 4) setImageCount(4) }}
                  className={cn(
                    'flex-1 rounded-lg px-3 py-2 text-sm font-medium transition-all',
                    mode === 'text2img' ? 'bg-background text-foreground shadow-sm' : 'text-muted-foreground hover:text-foreground'
                  )}
                >
                  {t('Text to Image')}
                </button>
                <button
                  type="button"
                  onClick={() => setMode('img2img')}
                  className={cn(
                    'flex-1 rounded-lg px-3 py-2 text-sm font-medium transition-all',
                    mode === 'img2img' ? 'bg-background text-foreground shadow-sm' : 'text-muted-foreground hover:text-foreground'
                  )}
                >
                  {t('Image to Image')}
                </button>
              </div>

              <div className="space-y-1.5">
                <label className="text-sm font-medium">{t('Model')}</label>
                {configured ? (
                  <div className="space-y-2"><div className="flex flex-wrap items-center gap-2"><div className="min-w-0 flex-1"><ImageModelPicker
                    models={allModels}
                    value={selectedModel}
                    userId={userId}
                    multiple={multiModel}
                    values={selectedModels}
                    onMultipleChange={setSelectedModels}
                    onChange={(model) => {
                      setSelectedModel(model)
                      setEnableWebSearch(false)
                      setSequentialImageGeneration(false)
                    }}
                  /></div><Button type="button" size="sm" variant={multiModel ? 'default' : 'outline'} onClick={() => { setMultiModel((current) => !current); if (!selectedModels.length && selectedModel) setSelectedModels([selectedModel]) }}>{t('Multi-model generation')}</Button></div>{multiModel && <p className="text-xs text-muted-foreground">{t('Select up to 3 models. The same prompt is submitted to every selected model.')}</p>}</div>
                ) : (
                  <p className="rounded-xl border border-dashed p-3 text-xs text-muted-foreground">
                    {t('No models configured. Go to Provider Settings to add providers and models.')}
                  </p>
                )}
              </div>

              <div className="space-y-1.5">
                <label className="text-sm font-medium">{t('Prompt')}</label>
                <Textarea
                  value={prompt}
                  onChange={(e) => setPrompt(e.target.value)}
                  placeholder={t('Describe the image you want to generate...')}
                  rows={4}
                  required
                />
              </div>

              <div className="space-y-1.5">
                <label className="text-sm font-medium">{t('Negative Prompt (optional)')}</label>
                <Input
                  value={negativePrompt}
                  onChange={(e) => setNegativePrompt(e.target.value)}
                  placeholder={t('What to avoid in the image...')}
                />
              </div>

              {mode === 'img2img' && (
                <div className="space-y-2">
                  <div className="flex items-center justify-between">
                    <label className="text-sm font-medium">
                      {t('Reference Images')} ({referenceFiles.length}/10)
                    </label>
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={() => fileInputRef.current && fileInputRef.current.click()}
                      disabled={referenceFiles.length >= 10}
                    >
                      <ImagePlus className="h-3.5 w-3.5" />
                      {t('Add Images')}
                    </Button>
                    <input
                      ref={fileInputRef}
                      type="file"
                      accept="image/*"
                      multiple
                      className="hidden"
                      onChange={handleFileSelect}
                    />
                  </div>
                  {referenceFiles.length > 0 ? (
                    <div className="grid grid-cols-5 gap-2">
                      {referenceFiles.map((file, i) => (
                        <div key={i} className="group relative">
                          <img
                            src={previewUrls[i]}
                            alt={file.name}
                            className="h-20 w-full rounded-lg object-cover"
                          />
                          <button
                            type="button"
                            onClick={() => removeReferenceFile(i)}
                            className="absolute -right-1 -top-1 hidden h-5 w-5 place-items-center rounded-full bg-destructive text-destructive-foreground group-hover:grid"
                          >
                            <X className="h-3 w-3" />
                          </button>
                        </div>
                      ))}
                    </div>
                  ) : (
                    <div
                      className="flex cursor-pointer flex-col items-center gap-2 rounded-xl border-2 border-dashed p-6 transition-colors hover:border-primary/50"
                      onClick={() => fileInputRef.current && fileInputRef.current.click()}
                    >
                      <Upload className="h-8 w-8 text-muted-foreground" />
                      <p className="text-xs text-muted-foreground">
                        {t('Drop images here or click to upload (max 10)')}
                      </p>
                    </div>
                  )}
                </div>
              )}

              {selectedModel && (selectedModel.supports_web_search || selectedModel.supports_sequential_images) && (
                <div className="space-y-2 rounded-xl border bg-muted/20 p-3">
                  <p className="text-sm font-medium">{t('Model Features')}</p>
                  {selectedModel.supports_web_search && <label className="flex cursor-pointer items-center justify-between gap-3 text-sm"><span><span className="block font-medium">{t('Enable web search')}</span><span className="block text-xs text-muted-foreground">{t('Allow the model to search current information while generating.')}</span></span><input type="checkbox" checked={enableWebSearch} onChange={(e) => setEnableWebSearch(e.target.checked)} /></label>}
                  {selectedModel.supports_sequential_images && mode === 'img2img' && <label className="flex cursor-pointer items-center justify-between gap-3 border-t pt-2 text-sm"><span><span className="block font-medium">{t('One image to multiple images')}</span><span className="block text-xs text-muted-foreground">{t('Use one reference image to generate a related image set.')}</span></span><input type="checkbox" checked={sequentialImageGeneration} onChange={(e) => { setSequentialImageGeneration(e.target.checked); if (!e.target.checked && imageCount > 4) setImageCount(4) }} /></label>}
                </div>
              )}

              <div className="rounded-xl border bg-muted/20 p-3">
                <div className="flex items-center justify-between gap-3 text-sm"><button type="button" className="min-w-0 text-left" onClick={() => setUseResolutionTier((value) => !value)}><span className="block font-medium">{useResolutionTier ? t('Resolution tier mode') : t('Exact resolution mode')}</span><span className="block text-xs text-muted-foreground">{t('Send size as 1K, 1.5K or 2K. Disable for exact pixel dimensions.')}</span></button><Switch checked={useResolutionTier} onCheckedChange={setUseResolutionTier} aria-label={t('Resolution tier mode')} /></div>
              </div>

              <div className="grid grid-cols-1 gap-3 min-[420px]:grid-cols-3">
                <div className="space-y-1.5">
                  <label className="text-sm font-medium">{t('Aspect Ratio')}</label>
                  <select
                    className="h-10 w-full rounded-xl border bg-background px-3 text-sm"
                    value={aspectRatio}
                    onChange={(e) => handleAspectRatioChange(e.target.value as AspectRatio)}
                  >
                    {ASPECT_RATIOS.map((ratio) => <option key={ratio} value={ratio}>{ratio}</option>)}
                  </select>
                </div>
                <div className="space-y-1.5">
                  <label className="text-sm font-medium">{useResolutionTier ? t('Resolution Tier') : t('Resolution')}</label>
                  <select
                    className="h-10 w-full rounded-xl border bg-background px-3 text-sm"
                    value={useResolutionTier ? resolutionTier : imageSize}
                    onChange={(e) => useResolutionTier ? setResolutionTier(e.target.value) : setImageSize(e.target.value)}
                  >
                    {(useResolutionTier ? ['1K', '1.5K', '2K'] : availableSizes).map((s) => (
                      <option key={s} value={s}>{s}</option>
                    ))}
                  </select>
                </div>
                <div className="space-y-1.5">
                  <label className="text-sm font-medium">{t('Count')}</label>
                  <select
                    className="h-10 w-full rounded-xl border bg-background px-3 text-sm"
                    value={imageCount}
                    onChange={(e) => setImageCount(Number(e.target.value))}
                  >
                    {Array.from({ length: sequentialImageGeneration ? 15 : 4 }, (_, index) => index + 1).map((n) => (
                      <option key={n} value={n}>{n}</option>
                    ))}
                  </select>
                </div>
              </div>

              {error && (
                <div className="rounded-xl border border-destructive/30 bg-destructive/5 p-3 text-xs text-destructive">
                  {error}
                </div>
              )}
              {submissionNotice && <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-3 text-xs text-emerald-700 dark:text-emerald-400"><span>{submissionNotice}<br />{t('You can continue submitting tasks and view progress in Task Center.')}</span><Button type="button" size="sm" variant="outline" onClick={() => { window.location.href = '/tasks?tab=image' }}>{t('View all tasks')}</Button></div>}

              <Button
                type="submit"
                className="w-full"
                disabled={isGenerating || !activeModels.length || !prompt.trim()}
              >
                {isGenerating ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    {t('Generating...')}
                  </>
                ) : (
                  <>
                    <Sparkles className="h-4 w-4" />
                    {t('Generate')}
                  </>
                )}
              </Button>
            </form>
          </CardContent>
        </Card>

        <Card className="h-fit">
          <CardHeader>
            <CardTitle className="text-base">{t('Current Settings')}</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3 text-sm">
            <div className="flex justify-between">
              <span className="text-muted-foreground">{t('Mode')}</span>
              <Badge variant="secondary">{mode === 'text2img' ? t('Text to Image') : t('Image to Image')}</Badge>
            </div>
            <div className="flex items-start justify-between gap-3">
              <span className="text-muted-foreground">{t('Model')}</span>
              <div className="space-y-1 text-right font-mono text-xs">{activeModels.length ? activeModels.map((model) => <div key={`${model.provider_id}/${model.model_id}`}>{model.display}<span className="ml-2 text-muted-foreground">{requestedSize} × {imageCount}</span></div>) : '--'}</div>
            </div>
            <div className="flex justify-between">
              <span className="text-muted-foreground">{t('Size Mode')}</span>
              <Badge variant="secondary">{useResolutionTier ? t('Resolution tier mode') : t('Exact resolution mode')}</Badge>
            </div>
            <div className="flex justify-between">
              <span className="text-muted-foreground">{useResolutionTier ? t('Resolution Tier') : t('Resolution')}</span>
              <span>{requestedSize}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-muted-foreground">{t('Count')}</span>
              <span>{imageCount}</span>
            </div>
            {mode === 'img2img' && (
              <div className="flex justify-between">
                <span className="text-muted-foreground">{t('References')}</span>
                <span>{referenceFiles.length}/10</span>
              </div>
            )}
            {enableWebSearch && <div className="flex justify-between"><span className="text-muted-foreground">{t('Web Search')}</span><Badge variant="secondary">{t('Enabled')}</Badge></div>}
            {sequentialImageGeneration && <div className="flex justify-between"><span className="text-muted-foreground">{t('Generation Mode')}</span><Badge variant="secondary">{t('One-to-many')}</Badge></div>}
            <div className="flex justify-between">
              <span className="text-muted-foreground">{t('Available Models')}</span>
              <span>{allModels.length}</span>
            </div>
            {allModels.length === 0 && (
              <p className="rounded-xl border border-dashed p-3 text-xs text-muted-foreground">
                {t('Configure providers and models in the Provider Settings tab to start generating.')}
              </p>
            )}
          </CardContent>
        </Card>
      </div>

      {generatedImages.length > 0 && (
        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle className="text-base">{t('Generated Images')}</CardTitle>
            <Button variant="ghost" size="sm" onClick={() => setGeneratedImages([])}>
              <Eraser className="h-3.5 w-3.5" />
              {t('Clear')}
            </Button>
          </CardHeader>
          <CardContent>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
              {generatedImages.map((img, i) => (
                <GeneratedImageCard
                  key={img.filename + '-' + i}
                  image={img}
                  onDownload={() => handleDownload(img.filename)}
                  onZoom={() => setZoomImage(img.filename)}
                />
              ))}
            </div>
          </CardContent>
        </Card>
      )}

      {zoomImage && (
        <div
          className="fixed inset-0 z-50 grid place-items-center bg-black/80 p-8"
          onClick={() => setZoomImage(null)}
        >
          <GeneratedImageDisplay filename={zoomImage} className="max-h-[90vh] max-w-[90vw] rounded-2xl object-contain" />
        </div>
      )}
      {quotaDialogOpen && <div className="fixed inset-0 z-50 grid place-items-center bg-black/50 p-4"><Card className="w-full max-w-md"><CardHeader><CardTitle>{t('Apply for image quota')}</CardTitle></CardHeader><CardContent><form className="space-y-4" onSubmit={async (event) => { event.preventDefault(); try { const application = await applyForImageQuota(requestedQuota); setPendingQuotaApplication(application); setQuotaDialogOpen(false) } catch (error) { setQuotaApplicationError(getRequestErrorMessage(error)) } }}><div className="space-y-1.5"><label className="text-sm font-medium">{t('Requested image count')}</label><Input type="number" min="1" max="1000000" value={requestedQuota} onChange={(event) => setRequestedQuota(Number(event.target.value))} /></div>{quotaApplicationError && <p className="text-sm text-destructive">{quotaApplicationError}</p>}<div className="flex justify-end gap-2"><Button type="button" variant="outline" onClick={() => setQuotaDialogOpen(false)}>{t('Cancel')}</Button><Button type="submit">{t('Submit application')}</Button></div></form></CardContent></Card></div>}
    </>
  )
}

function GeneratedImageCard({
  image,
  onDownload,
  onZoom,
}: {
  image: { filename: string; revised_prompt?: string; size_bytes: number }
  onDownload: () => void
  onZoom: () => void
}) {
  const { t } = useLanguage()
  return (
    <div className="group relative overflow-hidden rounded-xl border">
      <GeneratedImageDisplay filename={image.filename} className="h-48 w-full object-cover" />
      <div className="absolute inset-0 flex items-center justify-center gap-2 bg-black/40 opacity-0 transition-opacity group-hover:opacity-100">
        <Button size="sm" variant="secondary" onClick={onZoom}>
          <ZoomIn className="h-3.5 w-3.5" />
        </Button>
        <Button size="sm" variant="secondary" onClick={onDownload}>
          <Download className="h-3.5 w-3.5" />
        </Button>
      </div>
      <div className="p-2">
        <p className="truncate text-xs text-muted-foreground">{image.filename}</p>
        <p className="text-xs text-muted-foreground">{Math.round(image.size_bytes / 1024)} KB</p>
      </div>
    </div>
  )
}

function GeneratedImageDisplay({ filename, className }: { filename: string; className?: string }) {
  const [url, setUrl] = useState<string | null>(null)
  useEffect(() => {
    let active = true
    let objectUrl = ''
    fetchGeneratedImageBlob(filename)
      .then((blob) => {
        if (active) {
          objectUrl = URL.createObjectURL(blob)
          setUrl(objectUrl)
        }
      })
      .catch(() => undefined)
    return () => {
      active = false
      if (objectUrl) URL.revokeObjectURL(objectUrl)
    }
  }, [filename])

  if (!url) {
    return (
      <div className={cn('grid place-items-center bg-muted', className)}>
        <Loader2 className="h-5 w-5 animate-spin text-muted-foreground" />
      </div>
    )
  }
  return <img src={url} alt="" className={className} />
}
