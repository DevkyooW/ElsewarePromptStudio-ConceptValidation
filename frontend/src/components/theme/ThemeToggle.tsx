import { useTheme, type Theme } from './ThemeProvider'
import { cn } from '@/lib/utils'
import { Sun, Moon, Monitor } from 'lucide-react'
import { useLanguage } from '@/i18n/LanguageProvider'

interface ThemeToggleProps {
  className?: string
}

/**
 * Three-way segmented toggle: System / Light / Dark.
 * Hover lift + click press feedback.
 */
export function ThemeToggle({ className }: ThemeToggleProps) {
  const { theme, setTheme } = useTheme()
  const { t } = useLanguage()

  const options: Array<{ value: Theme; label: string; icon: React.ComponentType<{ className?: string }> }> = [
    { value: 'system', label: t('Auto'), icon: Monitor },
    { value: 'light', label: t('Light'), icon: Sun },
    { value: 'dark', label: t('Dark'), icon: Moon },
  ]

  return (
    <div
      role="radiogroup"
      aria-label={t('Theme')}
      className={cn(
        'inline-flex items-center gap-0.5 rounded-full border bg-card/60 p-1 shadow-sm backdrop-blur',
        className,
      )}
    >
      {options.map((opt) => {
        const active = theme === opt.value
        const Icon = opt.icon
        return (
          <button
            key={opt.value}
            role="radio"
            aria-checked={active}
            title={opt.label}
            onClick={() => setTheme(opt.value)}
            className={cn(
              'btn-press inline-flex h-7 w-7 items-center justify-center rounded-full transition-colors',
              active
                ? 'bg-primary text-primary-foreground shadow'
                : 'text-muted-foreground hover:bg-accent hover:text-accent-foreground',
            )}
          >
            <Icon className="h-3.5 w-3.5" />
          </button>
        )
      })}
    </div>
  )
}
