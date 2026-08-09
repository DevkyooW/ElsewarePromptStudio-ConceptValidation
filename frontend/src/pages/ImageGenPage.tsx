import { useEffect, useState } from 'react'
import { Image, Settings, Sparkles } from 'lucide-react'
import { useLanguage } from '@/i18n/LanguageProvider'
import { useImageGenStore } from '@/stores/imagegenStore'
import { getAllConfiguredModels, listProviders, type ProviderSummary } from '@/api/imagegenHub'
import { ImageGenPanel } from '@/components/imagegen/ImageGenPanel'
import { ImageGenConfigPanel } from '@/components/imagegen/ImageGenConfigPanel'
import { cn } from '@/lib/utils'
import { useAuthStore } from '@/stores/authStore'

type Tab = 'generate' | 'config'

function modelsFromProviders(providers: ProviderSummary[]) {
  return providers.flatMap((provider) => provider.models.map((model) => {
    const capabilities = provider.model_capabilities?.[model]
    return {
      display: `${provider.name}/${model}`,
      provider_id: provider.provider_id,
      model_id: model,
      protocol: provider.protocol,
      preset: provider.preset,
      supports_web_search: Boolean(capabilities?.web_search),
      supports_sequential_images: Boolean(capabilities?.sequential_image_generation),
    }
  }))
}

export function ImageGenPage() {
  const { t } = useLanguage()
  const [tab, setTab] = useState<Tab>('generate')
  const { setProviders, setAllModels, setSelectedModel } = useImageGenStore()
  const userId = useAuthStore((state) => state.user?.user_id)

  useEffect(() => {
    setProviders([])
    setAllModels([])
    setSelectedModel(null)
    loadData()
  }, [userId])

  useEffect(() => {
    const refresh = () => { if (document.visibilityState === 'visible') loadData() }
    window.addEventListener('focus', refresh)
    document.addEventListener('visibilitychange', refresh)
    return () => {
      window.removeEventListener('focus', refresh)
      document.removeEventListener('visibilitychange', refresh)
    }
  }, [userId])

  async function loadData() {
    try {
      const [providerResult, modelResult] = await Promise.allSettled([
        listProviders(),
        getAllConfiguredModels(),
      ])
      if (providerResult.status === 'fulfilled') setProviders(providerResult.value)
      if (modelResult.status === 'fulfilled') {
        const models = modelResult.value.length > 0 || providerResult.status !== 'fulfilled' ? modelResult.value : modelsFromProviders(providerResult.value)
        setAllModels(models)
        setSelectedModel(models[0] || null)
      } else if (providerResult.status === 'fulfilled') {
        const fallbackModels = modelsFromProviders(providerResult.value)
        setAllModels(fallbackModels)
        setSelectedModel(fallbackModels[0] || null)
      }
    } catch {
      // ignore
    }
  }

  return (
    <div className="space-y-6">
      {/* Hero strip */}
      <section className="relative overflow-hidden rounded-3xl border bg-card shadow-[var(--shadow-card)]">
        <div className="bg-brand-gradient px-4 py-6 sm:px-8 sm:py-8 md:px-12 md:py-10">
          <div className="flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
            <div className="max-w-xl">
              <div className="mb-3 inline-flex items-center gap-2 rounded-full border border-white/30 bg-white/15 px-3 py-1 text-xs font-medium banner-fg backdrop-blur">
                <Image className="h-3 w-3" />
                <span>{t('Image Generation')}</span>
              </div>
              <h1 className="text-2xl font-bold tracking-tight banner-fg sm:text-3xl md:text-4xl">
                {t('Image Generation Hub')}
              </h1>
              <p className="mt-2 text-sm banner-fg-muted md:text-base">
                {t('Generate images with multiple AI providers. Supports text-to-image and image-to-image modes.')}
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* Tab bar */}
      <div className="flex gap-1 overflow-x-auto rounded-2xl border bg-muted/30 p-1">
        <button
          onClick={() => setTab('generate')}
          className={cn(
            'flex items-center gap-2 rounded-xl px-4 py-2.5 text-sm font-medium transition-all',
            tab === 'generate'
              ? 'bg-background text-foreground shadow-sm'
              : 'text-muted-foreground hover:text-foreground'
          )}
        >
          <Sparkles className="h-4 w-4" />
          {t('Generate')}
        </button>
        <button
          onClick={() => setTab('config')}
          className={cn(
            'flex items-center gap-2 rounded-xl px-4 py-2.5 text-sm font-medium transition-all',
            tab === 'config'
              ? 'bg-background text-foreground shadow-sm'
              : 'text-muted-foreground hover:text-foreground'
          )}
        >
          <Settings className="h-4 w-4" />
          {t('Provider Settings')}
        </button>
      </div>

      {/* Content */}
      {tab === 'generate' ? (
        <ImageGenPanel onRefresh={loadData} />
      ) : (
        <ImageGenConfigPanel onRefresh={loadData} />
      )}
    </div>
  )
}
