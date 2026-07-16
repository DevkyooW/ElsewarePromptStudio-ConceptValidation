import { Languages } from 'lucide-react'
import { useLanguage } from '@/i18n/LanguageProvider'

export function LanguageToggle() {
  const { language, setLanguage, t } = useLanguage()

  return (
    <label className="inline-flex h-9 items-center gap-1.5 rounded-full border bg-card/60 px-2.5 text-xs text-muted-foreground shadow-sm backdrop-blur">
      <Languages className="h-4 w-4" aria-hidden="true" />
      <select
        aria-label={t('Language')}
        className="bg-transparent text-xs font-medium text-foreground outline-none"
        value={language}
        onChange={(event) => setLanguage(event.target.value as 'en' | 'zh-CN')}
      >
        <option value="en">English</option>
        <option value="zh-CN">简体中文</option>
      </select>
    </label>
  )
}
