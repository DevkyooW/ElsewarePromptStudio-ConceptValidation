import { useEffect, useState } from 'react'
import { useAppStore } from '@/stores/appStore'
import { useAuthStore } from '@/stores/authStore'
import { ThemeToggle } from '@/components/theme/ThemeToggle'
import { AccentColorPicker } from '@/components/theme/AccentColorPicker'
import { LanguageToggle } from '@/components/i18n/LanguageToggle'
import { useTheme } from '@/components/theme/ThemeProvider'
import { useLanguage } from '@/i18n/LanguageProvider'
import { getSystemInfo, getSystemResourceStatus, type SystemResourceStatus } from '@/api/system'
import { Bell, LogOut, Sparkles, UserRound } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { useAgentCenter } from '@/components/agents/AgentCenter'

export function Header() {
  const { isOnboarded } = useAppStore()
  const { user, logout } = useAuthStore()
  const { resolved } = useTheme()
  const { t } = useLanguage()
  const navigate = useNavigate()
  const { notificationCount, openNotifications } = useAgentCenter()
  const [resourceStatus, setResourceStatus] = useState<SystemResourceStatus | null>(null)
  const [appVersion, setAppVersion] = useState('')

  useEffect(() => {
    if (!user) return
    let active = true
    const refresh = async () => {
      try {
        const [status, info] = await Promise.all([getSystemResourceStatus(), getSystemInfo()])
        if (active) { setResourceStatus(status); setAppVersion(info.version) }
      } catch {
        // Keep the last known status when a transient monitoring request fails.
      }
    }
    refresh()
    const timer = window.setInterval(refresh, 30_000)
    return () => {
      active = false
      window.clearInterval(timer)
    }
  }, [user?.user_id])

  const isPerformanceLimited = isOnboarded && resourceStatus?.status === 'performance_limited'
  const statusLabel = !isOnboarded
    ? t('Setup required')
    : isPerformanceLimited
      ? t('Performance limited')
      : t('System ready')

  return (
    <header className="sticky top-0 z-30 flex h-14 shrink-0 items-center justify-between border-b border-border/60 bg-background/70 px-3 backdrop-blur-md transition-colors sm:h-16 sm:px-6">
      <div className="flex items-center gap-3">
        <div className="flex items-center gap-2.5">
          <div className="bg-brand-gradient grid h-8 w-8 place-items-center rounded-xl shadow-sm">
            <Sparkles className="h-4 w-4 banner-fg" />
          </div>
          <div className="hidden flex-col leading-tight min-[390px]:flex">
            <span className="max-w-36 truncate text-sm font-semibold tracking-tight sm:max-w-none">
              Elseware Prompt Studio
            </span>
            <span className="text-[10px] font-medium uppercase tracking-wider text-muted-foreground">
              {appVersion ? `v${appVersion}` : ''}
            </span>
          </div>
        </div>
      </div>

      <div className="flex items-center gap-2">
        <div className="hidden items-center gap-2 rounded-full border bg-card/60 px-3 py-1.5 text-xs shadow-sm backdrop-blur sm:flex">
          <span
            className={`relative inline-flex h-2 w-2 rounded-full ${isPerformanceLimited
              ? 'system-performance-indicator'
              : isOnboarded ? 'bg-[hsl(var(--success))]' : 'bg-[hsl(var(--warning))]'}`}
          >
            {!isPerformanceLimited && <span
              className={`absolute inset-0 animate-ping rounded-full ${
                isOnboarded ? 'bg-[hsl(var(--success))]' : 'bg-[hsl(var(--warning))]'
              } opacity-75`}
            />}
          </span>
          <span className="text-muted-foreground">
            {statusLabel}
          </span>
        </div>

        {user && (
          <button onClick={() => navigate('/account')} className="hidden rounded-full border bg-card/60 px-3 py-1.5 text-left text-xs shadow-sm backdrop-blur hover:bg-card md:block">
            <span className="font-medium">{user.nickname || user.name || user.username || user.email}</span>
            <span className="ml-2 text-muted-foreground">{t(user.role)}</span>
          </button>
        )}

        <button
          aria-label={t('Notifications')}
          onClick={openNotifications}
          className="btn-press relative inline-flex h-9 w-9 items-center justify-center rounded-full border bg-card/60 text-muted-foreground shadow-sm backdrop-blur transition-colors hover:bg-card hover:text-foreground"
        >
          <Bell className="h-4 w-4" />
          {notificationCount > 0 && <span className="absolute -right-1 -top-1 grid min-h-5 min-w-5 place-items-center rounded-full bg-destructive px-1 text-[9px] font-bold text-destructive-foreground">{notificationCount > 99 ? '99+' : notificationCount}</span>}
        </button>

        <div className="hidden sm:block"><LanguageToggle /></div>
        <ThemeToggle />
        <div className="hidden lg:block"><AccentColorPicker /></div>
        <button aria-label={t('My account')} title={t('My account')} onClick={() => navigate('/account')} className="btn-press inline-flex h-9 w-9 items-center justify-center rounded-full border bg-card/60 text-muted-foreground shadow-sm backdrop-blur transition-colors hover:bg-card hover:text-foreground"><UserRound className="h-4 w-4" /></button>
        <button
          aria-label={t('Sign out')}
          onClick={() => {
            logout()
            navigate('/login')
          }}
          className="btn-press relative hidden h-9 w-9 items-center justify-center rounded-full border bg-card/60 text-muted-foreground shadow-sm backdrop-blur transition-colors hover:bg-card hover:text-foreground sm:inline-flex"
        >
          <LogOut className="h-4 w-4" />
        </button>
      </div>
    </header>
  )
}
