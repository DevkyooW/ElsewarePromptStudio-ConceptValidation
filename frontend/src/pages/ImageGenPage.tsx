import { useEffect, useState } from 'react'
import { Image, Settings, Sparkles } from 'lucide-react'
import { useLanguage } from '@/i18n/LanguageProvider'
import { useImageGenStore } from '@/stores/imagegenStore'
import { getAllConfiguredModels, listProviders } from '@/api/imagegenHub'
import { ImageGenPanel } from '@/components/imagegen/ImageGenPanel'
import { ImageGenConfigPanel } from '@/components/imagegen/ImageGenConfigPanel'
import { cn } from '@/lib/utils'
import { useAuthStore } from '@/stores/authStore'

type Tab = 'generate' | 'config'

export function ImageGenPage() {
  const { t } = useLanguage()
  const isAdmin = useAuthStore((state) => state.user?.role === 'admin')
  const [tab, setTab] = useState<Tab>('generate')
  const { setProviders, setAllModels } = useImageGenStore()

  useEffect(() => {
    loadData()
  }, [])

  async function loadData() {
    try {
      const [providers, models] = await Promise.all([
        listProviders(),
        getAllConfiguredModels(),
      ])
      setProviders(providers)
      setAllModels(models)
    } catch {
      // ignore
    }
  }

  return (
    <div className="space-y-6">
      {/* Hero strip */}
      <section className="relative overflow-hidden rounded-3xl border bg-card shadow-[var(--shadow-card)]">
        <div className="bg-brand-gradient px-8 py-10 md:px-12">
          <div className="flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
            <div className="max-w-xl">
              <div className="mb-3 inline-flex items-center gap-2 rounded-full border border-white/30 bg-white/15 px-3 py-1 text-xs font-medium banner-fg backdrop-blur">
                <Image className="h-3 w-3" />
                <span>{t('Image Generation')}</span>
              </div>
              <h1 className="text-3xl font-bold tracking-tight banner-fg md:text-4xl">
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
      <div className="flex gap-1 rounded-2xl border bg-muted/30 p-1">
        {isAdmin && <button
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
        </button>}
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
      {tab === 'generate' || !isAdmin ? (
        <ImageGenPanel onRefresh={loadData} />
      ) : (
        <ImageGenConfigPanel onRefresh={loadData} />
      )}
    </div>
  )
}
