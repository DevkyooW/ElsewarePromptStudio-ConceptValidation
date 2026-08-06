import { Card, CardContent } from '@/components/ui/Card'
import { Button } from '@/components/ui/Button'
import { FileText, Settings, Database, Cpu, ArrowRight, Sparkles, BarChart3, Wand2 } from 'lucide-react'
import { Link } from 'react-router-dom'
import { useLanguage } from '@/i18n/LanguageProvider'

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

const steps = [
  { n: 1, text: 'Configure system settings and modules' },
  { n: 2, text: 'Create a project and import scripts' },
  { n: 3, text: 'Generate structured prompts with AI' },
  { n: 4, text: 'Annotate, edit, and compare prompts' },
  { n: 5, text: 'Export refined data for fine-tuning' },
]

export function Dashboard() {
  const { t } = useLanguage()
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
        <Card interactiveLg className="lg:col-span-3">
          <CardContent className="p-8">
            <div className="mb-6 flex items-center gap-3">
              <span className="grid h-9 w-9 place-items-center rounded-xl bg-primary/10 text-primary">
                <Sparkles className="h-4 w-4" />
              </span>
              <h3 className="text-lg font-semibold tracking-tight">
                {t('Getting started')}
              </h3>
            </div>
            <ol className="space-y-3">
              {steps.map((step) => (
                <li
                  key={step.n}
                  className="group flex items-start gap-3 rounded-xl px-3 py-2.5 transition-colors hover:bg-accent"
                >
                  <span className="mt-0.5 grid h-6 w-6 flex-shrink-0 place-items-center rounded-full bg-primary/10 text-xs font-semibold text-primary transition-transform group-hover:scale-110">
                    {step.n}
                  </span>
                  <span className="text-sm leading-relaxed">{t(step.text)}</span>
                </li>
              ))}
            </ol>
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
