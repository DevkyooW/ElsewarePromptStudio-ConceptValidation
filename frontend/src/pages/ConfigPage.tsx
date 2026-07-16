import { ConfigPanel } from '@/components/config/ConfigPanel'
import { Settings, FileCode2 } from 'lucide-react'
import { useLanguage } from '@/i18n/LanguageProvider'

export function ConfigPage() {
  const { t } = useLanguage()
  return (
    <div className="space-y-8">
      {/* Hero strip */}
      <section className="relative overflow-hidden rounded-3xl border bg-card shadow-[var(--shadow-card)]">
        <div className="bg-brand-gradient px-8 py-10 md:px-12">
          <div className="flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
            <div className="max-w-xl">
              <div className="mb-3 inline-flex items-center gap-2 rounded-full border border-white/30 bg-white/15 px-3 py-1 text-xs font-medium text-white backdrop-blur">
                <Settings className="h-3 w-3" />
                <span>{t('System configuration')}</span>
              </div>
              <h1 className="text-3xl font-bold tracking-tight text-white md:text-4xl">
                {t('Configuration')}
              </h1>
              <p className="mt-2 text-sm text-white/80 md:text-base">
                {t('Edit global settings and per-module configuration. File conflicts are resolved in favor of the on-disk file.')}
              </p>
            </div>
            <div className="flex items-center gap-2 rounded-full border border-white/30 bg-white/10 px-4 py-2 text-xs font-medium text-white backdrop-blur">
              <FileCode2 className="h-3.5 w-3.5" />
              <span>{t('Files are auto-synced')}</span>
            </div>
          </div>
        </div>
      </section>

      <ConfigPanel />
    </div>
  )
}
