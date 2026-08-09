import { Link, useLocation } from 'react-router-dom'
import { cn } from '@/lib/utils'
import {
  LayoutDashboard,
  Settings,
  FileText,
  FolderKanban,
  ListTodo,
  Users,
  ChevronLeft,
  ChevronRight,
  Sparkles,
  Image as ImageIcon,
} from 'lucide-react'
import { Button } from '@/components/ui/Button'
import { useAppStore } from '@/stores/appStore'
import { useLanguage } from '@/i18n/LanguageProvider'

const navItems = [
  { to: '/', icon: LayoutDashboard, label: 'Dashboard', description: 'Overview' },
  { to: '/projects', icon: FolderKanban, label: 'Projects', description: 'Workspaces' },
  { to: '/tasks', icon: ListTodo, label: 'Task center', description: 'Agent tasks and plans' },
  { to: '/imagegen', icon: ImageIcon, label: 'Image Generation', description: 'AI image creation' },
  { to: '/config', icon: Settings, label: 'Configuration', description: 'System settings' },
  { to: '/annotations', icon: FileText, label: 'Annotations', description: 'Quality tracking' },
  { to: '/team', icon: Users, label: 'Team', description: 'Accounts' },
]

export function Sidebar() {
  const location = useLocation()
  const { sidebarOpen, toggleSidebar } = useAppStore()
  const { t } = useLanguage()

  return (<>
    <aside
      className={cn(
        'hidden flex-col border-r border-border/60 bg-background transition-[width] duration-300 ease-out md:flex',
        sidebarOpen ? 'w-72' : 'w-[72px]',
      )}
    >
      {/* Brand */}
      <div className="flex h-16 items-center gap-2.5 border-b border-border/60 px-5">
        <div className="bg-brand-gradient grid h-9 w-9 flex-shrink-0 place-items-center rounded-xl shadow-sm">
          <Sparkles className="h-4 w-4 banner-fg" />
        </div>
        {sidebarOpen && (
          <div className="flex flex-col leading-tight">
            <span className="text-sm font-semibold tracking-tight">Elseware</span>
            <span className="text-[10px] font-medium uppercase tracking-wider text-muted-foreground">
              Prompt Studio
            </span>
          </div>
        )}
      </div>

      {/* Nav */}
      <nav className="flex-1 space-y-1.5 p-3">
        {navItems.map((item) => {
          const isActive =
            location.pathname === item.to ||
            (item.to !== '/' && location.pathname.startsWith(item.to))
          const Icon = item.icon
          return (
            <Link
              key={item.to}
              to={item.to}
              className={cn(
                'group flex items-center gap-3 rounded-2xl px-3 py-2.5 transition-all',
                isActive
                  ? 'bg-primary text-primary-foreground shadow-md shadow-primary/20'
                  : 'text-muted-foreground hover:bg-accent hover:text-accent-foreground',
              )}
            >
              <span
                className={cn(
                  'grid h-9 w-9 flex-shrink-0 place-items-center rounded-xl transition-colors',
                  isActive
                    ? 'bg-white/20'
                    : 'bg-muted group-hover:bg-background',
                )}
              >
                <Icon className="h-4 w-4" />
              </span>
              {sidebarOpen && (
                <div className="flex min-w-0 flex-col leading-tight">
                  <span className="truncate text-sm font-medium">
                    {t(item.label)}
                  </span>
                  <span
                    className={cn(
                      'truncate text-[11px]',
                      isActive
                        ? 'text-primary-foreground/70'
                        : 'text-muted-foreground/70',
                    )}
                  >
                    {t(item.description)}
                  </span>
                </div>
              )}
              {sidebarOpen && isActive && (
                <span className="ml-auto h-1.5 w-1.5 rounded-full bg-white/80" />
              )}
            </Link>
          )
        })}
      </nav>

      {/* Collapse */}
      <div className="border-t border-border/60 p-3">
        <Button
          variant="ghost"
          size="sm"
          className={cn('w-full', !sidebarOpen && 'px-0')}
          onClick={toggleSidebar}
        >
          {sidebarOpen ? (
            <>
              <ChevronLeft className="h-4 w-4" />
              <span className="text-xs">{t('Collapse')}</span>
            </>
          ) : (
            <ChevronRight className="h-4 w-4" />
          )}
        </Button>
      </div>
    </aside>
    <nav className="mobile-bottom-nav fixed inset-x-0 bottom-0 z-50 flex items-stretch gap-1 overflow-x-auto border-t bg-background/95 px-2 pb-[max(0.5rem,env(safe-area-inset-bottom))] pt-2 shadow-[0_-8px_24px_-16px_rgba(0,0,0,.5)] backdrop-blur-md md:hidden">
      {navItems.map((item) => {
        const active = location.pathname === item.to || (item.to !== '/' && location.pathname.startsWith(item.to))
        const Icon = item.icon
        return <Link key={item.to} to={item.to} className={cn('flex min-w-[64px] flex-1 flex-col items-center gap-1 rounded-xl px-2 py-1.5 text-[10px] font-medium', active ? 'bg-primary text-primary-foreground' : 'text-muted-foreground')}>
          <Icon className="h-5 w-5" /><span className="max-w-[72px] truncate">{t(item.label)}</span>
        </Link>
      })}
    </nav>
  </>)
}


