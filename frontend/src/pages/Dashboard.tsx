import { useEffect, useState } from 'react'
import { Card, CardContent } from '@/components/ui/Card'
import { Button } from '@/components/ui/Button'
import { FileText, Settings, Database, Cpu, ArrowRight, Sparkles, BarChart3, Wand2 } from 'lucide-react'
import { Link } from 'react-router-dom'
import { useLanguage } from '@/i18n/LanguageProvider'
import { getMyLlmUsage, type LlmUsageSummary } from '@/api/system'

const stats = [
  {
    key: 'annotations',
    icon: FileText,
    label: 'Annotations',
    value: '0',
    accent: 'from-orange-400 to-rose-500',
    to: '/annotations',
  },
  {
    key: 'projects',
    icon: Database,
    label: 'Projects',
    value: '0',
    accent: 'from-emerald-400 to-teal-500',
    to: '/annotations',
  },
  {
    key: 'quality',
    icon: BarChart3,
    label: 'Avg quality',
    value: '—',
    accent: 'from-violet-400 to-indigo-500',
    to: '/annotations',
  },
  {
    key: 'status',
    icon: Cpu,
    label: 'System',
    value: 'Ready',
    accent: 'from-amber-400 to-orange-500',
    to: '/config',
  },
]

const formatTokens = (value: number) => value >= 1_000_000 ? `${(value / 1_000_000).toFixed(2)}M` : value >= 1_000 ? `${(value / 1_000).toFixed(1)}K` : String(value)

export function Dashboard() {
  const { t } = useLanguage()
  const [usagePeriod, setUsagePeriod] = useState<LlmUsageSummary['period']>('total')
  const [usage, setUsage] = useState<LlmUsageSummary>({ period: 'total', calls: 0, input_tokens: 0, output_tokens: 0, models: [] })
  useEffect(() => { getMyLlmUsage(usagePeriod).then(setUsage).catch(() => undefined) }, [usagePeriod])
  const modelTotal = Math.max(1, usage.models.reduce((sum, item) => sum + item.calls, 0))
  const colors = ['hsl(var(--primary))', '#22c55e', '#f59e0b', '#8b5cf6', '#06b6d4']
  let angle = 0
  const pie = usage.models.length ? `conic-gradient(${usage.models.map((item, index) => { const start = angle; angle += item.calls / modelTotal * 360; return `${colors[index % colors.length]} ${start}deg ${angle}deg` }).join(',')})` : 'hsl(var(--muted))'
  return (
    <div className="space-y-10">
      {/* HERO — echoes MiniMax's centered, big-title hero with a gradient banner */}
      <section className="relative overflow-hidden rounded-3xl border bg-card shadow-[var(--shadow-card)]">
        <div className="bg-brand-gradient relative px-8 py-14 md:px-14 md:py-20">
          {/* decorative shapes */}
          <div className="pointer-events-none absolute inset-0 opacity-30">
            <div className="absolute -left-10 top-10 h-32 w-32 rounded-full bg-white/40 blur-2xl" />
            <div className="absolute right-10 bottom-10 h-40 w-40 rounded-full bg-[hsl(var(--brand-200)/0.6)] blur-3xl dark:bg-[hsl(var(--brand-500)/0.3)]" />
          </div>

          <div className="relative mx-auto max-w-3xl text-center">
            <div className="surface-lift-lg mb-6 inline-flex items-center gap-2 rounded-full border border-white/30 bg-white/15 px-4 py-1.5 text-xs font-medium banner-fg backdrop-blur">
              <Sparkles className="h-3.5 w-3.5" />
              <span>{t('Prompt · Annotate · Improve · Export')}</span>
            </div>

            <h1 className="text-4xl font-bold tracking-tight banner-fg md:text-5xl lg:text-6xl">
              Elseware Prompt Studio
            </h1>

            <p className="mx-auto mt-5 max-w-xl text-base banner-fg-muted md:text-lg">
              {t('Generate, annotate, and refine cinematic prompts. Track quality, gather feedback, and ship training-ready data — all in one place.')}
            </p>

            <div className="mt-8 flex flex-wrap items-center justify-center gap-3">
              <Link to="/annotations">
                <Button
                  size="lg"
                  className="bg-white text-foreground hover:bg-white/90 hover:shadow-lg"
                >
                  <Wand2 className="h-4 w-4" />
                  {t('Start with Annotations')}
                </Button>
              </Link>
              <Link to="/config">
                <Button
                  size="lg"
                  variant="glass"
                  className="border-white/30 bg-white/10 banner-fg hover:bg-white/20"
                >
                  {t('Configure system')}
                  <ArrowRight className="h-4 w-4" />
                </Button>
              </Link>
            </div>
          </div>
        </div>
      </section>

      {/* STAT TILES — large, rounded, hover-lift, gradient accent */}
      <section>
        <div className="mb-4 flex items-baseline justify-between">
          <h2 className="text-lg font-semibold tracking-tight">{t('At a glance')}</h2>
          <span className="text-xs text-muted-foreground">
            {t('Hover any tile for a closer look')}
          </span>
        </div>
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
          {stats.map((s) => {
            const Icon = s.icon
            return (
              <Link key={s.key} to={s.to}>
                <Card interactiveLg className="overflow-hidden">
                  <CardContent className="p-6">
                    <div className="flex items-start justify-between">
                      <div
                        className={`grid h-11 w-11 place-items-center rounded-2xl bg-gradient-to-br ${s.accent} text-white shadow-sm`}
                      >
                        <Icon className="h-5 w-5" />
                      </div>
                      <ArrowRight className="h-4 w-4 text-muted-foreground/40 transition-transform duration-300 group-hover:translate-x-0.5" />
                    </div>
                    <div className="mt-5">
                      <p className="text-xs font-medium uppercase tracking-wider text-muted-foreground">
                        {t(s.label)}
                      </p>
                      <p className="mt-1 text-3xl font-bold tracking-tight">
                        {t(s.value)}
                      </p>
                    </div>
                  </CardContent>
                </Card>
              </Link>
            )
          })}
        </div>
      </section>

      {/* QUICK ACTIONS + GETTING STARTED */}
      <section className="grid gap-5 lg:grid-cols-5">
        <Card className="lg:col-span-3">
          <CardContent className="p-8">
            <div className="mb-6 flex flex-wrap items-center gap-3">
              <span className="grid h-9 w-9 place-items-center rounded-xl bg-primary/10 text-primary">
                <Sparkles className="h-4 w-4" />
              </span>
              <h3 className="text-lg font-semibold tracking-tight">
                {t('Personal token usage')}
              </h3>
              <div className="ml-auto flex flex-wrap gap-1">{(['total', 'day', 'week', 'month'] as const).map((period) => <Button size="sm" variant={usagePeriod === period ? 'default' : 'outline'} key={period} onClick={() => setUsagePeriod(period)}>{t(period === 'total' ? 'Total' : period === 'day' ? 'Daily' : period === 'week' ? 'Weekly' : 'Monthly')}</Button>)}</div>
            </div>
            <div className="grid gap-5 sm:grid-cols-3"><div className="rounded-xl border p-4"><p className="text-xs text-muted-foreground">{t('LLM calls')}</p><p className="mt-1 text-2xl font-bold">{usage.calls}</p></div><div className="rounded-xl border p-4"><p className="text-xs text-muted-foreground">{t('Input tokens')}</p><p className="mt-1 text-2xl font-bold">{formatTokens(usage.input_tokens)}</p></div><div className="rounded-xl border p-4"><p className="text-xs text-muted-foreground">{t('Output tokens')}</p><p className="mt-1 text-2xl font-bold">{formatTokens(usage.output_tokens)}</p></div></div>
            <div className="mt-6 flex flex-wrap items-center gap-6"><div className="h-36 w-36 shrink-0 rounded-full" style={{ background: pie }} aria-label={t('Model usage share')} /><div className="min-w-0 flex-1 space-y-2">{usage.models.length ? usage.models.map((item, index) => <div className="flex items-center gap-2 text-sm" key={item.model}><span className="h-3 w-3 rounded-full" style={{ background: colors[index % colors.length] }} /><span className="min-w-0 flex-1 truncate">{item.model}</span><span>{Math.round(item.calls / modelTotal * 100)}%</span></div>) : <p className="text-sm text-muted-foreground">{t('No LLM usage in this period.')}</p>}</div></div>
          </CardContent>
        </Card>

        <Card interactiveLg className="lg:col-span-2">
          <CardContent className="flex h-full flex-col p-8">
            <div className="mb-6 flex items-center gap-3">
              <span className="grid h-9 w-9 place-items-center rounded-xl bg-primary/10 text-primary">
                <Settings className="h-4 w-4" />
              </span>
              <h3 className="text-lg font-semibold tracking-tight">{t('Quick actions')}</h3>
            </div>
            <div className="flex flex-1 flex-col gap-2">
              <Link to="/annotations">
                <Button variant="outline" className="w-full justify-between">
                  <span className="flex items-center gap-2">
                    <FileText className="h-4 w-4" />
                    {t('Open Annotations')}
                  </span>
                  <ArrowRight className="h-4 w-4" />
                </Button>
              </Link>
              <Link to="/config">
                <Button variant="outline" className="w-full justify-between">
                  <span className="flex items-center gap-2">
                    <Settings className="h-4 w-4" />
                    {t('System Configuration')}
                  </span>
                  <ArrowRight className="h-4 w-4" />
                </Button>
              </Link>
              <div className="mt-auto rounded-2xl border bg-muted/40 p-4">
                <p className="text-xs font-medium text-muted-foreground">
                  {t('Tip')}
                </p>
                <p className="mt-1 text-sm leading-relaxed">
                  {t('Toggle the theme from the header — auto follows your OS.')}
                </p>
              </div>
            </div>
          </CardContent>
        </Card>
      </section>
    </div>
  )
}
