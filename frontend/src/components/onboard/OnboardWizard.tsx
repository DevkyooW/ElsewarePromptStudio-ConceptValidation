import { useState, useEffect, type ChangeEvent, type Dispatch, type SetStateAction } from 'react'
import { useNavigate } from 'react-router-dom'
import { Button } from '@/components/ui/Button'
import { Progress } from '@/components/ui/Progress'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/Card'
import { Input } from '@/components/ui/Input'
import {
  getOnboardStatus,
  getOnboardDefaults,
  completeStep,
  completeOnboard,
  createAdmin,
  runPreflight,
  type OnboardStatus,
} from '@/api/onboard'
import { ArrowLeft, ArrowRight, Check, Sparkles, PartyPopper } from 'lucide-react'
import { cn } from '@/lib/utils'
import { useLanguage } from '@/i18n/LanguageProvider'

const STEPS = [
  { id: 'welcome', title: 'Welcome', icon: '👋' },
  { id: 'database', title: 'Database', icon: '🗄️' },
  { id: 'redis', title: 'Redis', icon: '⚡' },
  { id: 'security', title: 'Security', icon: '🔒' },
  { id: 'ai', title: 'AI', icon: '🤖' },
  { id: 'storage', title: 'Storage', icon: '💾' },
  { id: 'admin', title: 'Admin', icon: '👤' },
  { id: 'complete', title: 'Complete', icon: '🎉' },
]

interface OnboardWizardProps {
  onComplete?: () => void
}

export function OnboardWizard({ onComplete }: OnboardWizardProps) {
  const { t } = useLanguage()
  const navigate = useNavigate()
  const [status, setStatus] = useState<OnboardStatus | null>(null)
  const [currentStepIndex, setCurrentStepIndex] = useState(0)
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [formData, setFormData] = useState<Record<string, string>>({
    databaseUrl: 'postgresql+asyncpg://postgres:postgres@localhost:5432/elseware',
    redisUrl: 'redis://localhost:6379/0',
    corsOrigins: 'http://localhost:5173',
    routerEndpoint: 'http://localhost:20128/v1',
    aiMode: '9router',
    aiApiKey: '',
    redisPassword: '',
    dataDir: './data',
    assetsDir: './data/assets',
    adminEmail: '',
    adminPassword: '',
  })

  useEffect(() => {
    loadStatus()
    loadDefaults()
  }, [])

  async function loadDefaults() {
    try {
      const defaults = await getOnboardDefaults()
      setFormData((prev) => ({
        ...prev,
        databaseUrl: defaults.database_url || prev.databaseUrl,
        redisUrl: defaults.redis_url || prev.redisUrl,
        corsOrigins: defaults.cors_origins?.length ? defaults.cors_origins.join(', ') : prev.corsOrigins,
        routerEndpoint: defaults.model_connection?.endpoint || prev.routerEndpoint,
        aiMode: defaults.model_connection?.mode === 'custom' ? 'custom' : '9router',
        dataDir: defaults.data_dir || prev.dataDir,
        assetsDir: defaults.assets_dir || prev.assetsDir,
      }))
    } catch {
      // Defaults are best-effort; fall back to the built-in values.
    }
  }

  async function loadStatus() {
    try {
      const data = await getOnboardStatus()
      setStatus(data)
      const currentIndex = STEPS.findIndex((s) => s.id === data.current_step)
      if (currentIndex >= 0) {
        setCurrentStepIndex(currentIndex)
      }
    } catch (err) {
      setError(t('Failed to load onboarding status'))
    }
  }

  async function handleNext() {
    const currentStep = STEPS[currentStepIndex]
    setIsLoading(true)
    setError(null)
    try {
      if (currentStep.id === 'admin') {
        await createAdmin(formData.adminEmail, formData.adminPassword, 'Admin')
      } else {
        await completeStep(currentStep.id, buildStepPayload(currentStep.id, formData))
      }
      if (currentStepIndex < STEPS.length - 1) {
        setCurrentStepIndex(currentStepIndex + 1)
      }
    } catch (err) {
      setError(`${t('Failed to complete step')}: ${t(currentStep.title)}`)
    } finally {
      setIsLoading(false)
    }
  }

  async function handleFinish() {
    setIsLoading(true)
    setError(null)
    try {
      const preflight = await runPreflight()
      if (!preflight.all_passed) {
        setError(`${t('Preflight failed')}: ${preflight.errors.join(', ')}`)
        setIsLoading(false)
        return
      }
      await completeOnboard()
      onComplete?.()
      navigate('/')
    } catch (err) {
      setError(t('Failed to complete onboarding'))
    } finally {
      setIsLoading(false)
    }
  }

  const currentStep = STEPS[currentStepIndex]
  const progress = ((currentStepIndex + 1) / STEPS.length) * 100

  return (
    <Card className="shadow-[var(--shadow-floating)]">
      {/* Step strip */}
      <div className="border-b border-border/60 px-6 py-4">
        <div className="mb-3 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <span className="grid h-9 w-9 place-items-center rounded-xl bg-primary/10 text-lg">
              {currentStep.icon}
            </span>
            <div>
              <div className="text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">
                {t('Step {current} / {total}', { current: currentStepIndex + 1, total: STEPS.length })}
              </div>
              <div className="text-sm font-semibold">{t(currentStep.title)}</div>
            </div>
          </div>
          <span className="text-xs text-muted-foreground">{Math.round(progress)}%</span>
        </div>
        <Progress value={progress} />
      </div>

      <CardContent className="space-y-6 p-6 md:p-8">
        {error && (
          <div className="rounded-2xl border border-destructive/30 bg-destructive/10 p-4 text-sm text-destructive">
            {error}
          </div>
        )}

        <StepContent stepId={currentStep.id} data={formData} setData={setFormData} />

        <div className="flex items-center justify-between gap-3 pt-2">
          <Button
            variant="outline"
            onClick={() => setCurrentStepIndex(Math.max(0, currentStepIndex - 1))}
            disabled={currentStepIndex === 0 || isLoading}
          >
            <ArrowLeft className="h-4 w-4" />
            {t('Back')}
          </Button>

          {currentStepIndex === STEPS.length - 1 ? (
            <Button onClick={handleFinish} disabled={isLoading} size="lg">
              {isLoading ? t('Finishing…') : (
                <>
                  <Check className="h-4 w-4" />
                  {t('Finish setup')}
                </>
              )}
            </Button>
          ) : (
            <Button onClick={handleNext} disabled={isLoading} size="lg">
              {isLoading ? t('Loading…') : (
                <>
                  {t('Next')}
                  <ArrowRight className="h-4 w-4" />
                </>
              )}
            </Button>
          )}
        </div>
      </CardContent>
    </Card>
  )
}

function buildStepPayload(stepId: string, data: Record<string, string>) {
  if (stepId === 'database') {
    return { url: data.databaseUrl }
  }
  if (stepId === 'redis') {
    return { url: data.redisUrl, ...(data.redisPassword ? { password: data.redisPassword } : {}) }
  }
  if (stepId === 'security') {
    return {
      jwt: { algorithm: 'HS256' },
      cors: {
        origins: data.corsOrigins.split(',').map((v) => v.trim()).filter(Boolean),
        allow_credentials: true,
        allow_methods: ['GET', 'POST', 'PUT', 'DELETE', 'PATCH', 'OPTIONS'],
        allow_headers: ['*'],
      },
    }
  }
  if (stepId === 'ai') {
    return {
      model_connection: {
        mode: data.aiMode === 'custom' ? 'custom' : '9router',
        protocol: 'openai',
        endpoint: data.routerEndpoint,
        api_key: data.aiApiKey || '',
      },
    }
  }
  if (stepId === 'storage') {
    return { data_dir: data.dataDir, assets_dir: data.assetsDir, temp_dir: './data/temp' }
  }
  return {}
}

function StepContent({
  stepId,
  data,
  setData,
}: {
  stepId: string
  data: Record<string, string>
  setData: Dispatch<SetStateAction<Record<string, string>>>
}) {
  const { t } = useLanguage()
  const bind = (key: string) => ({
    value: data[key] || '',
    onChange: (e: ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) =>
      setData((prev) => ({ ...prev, [key]: e.target.value })),
  })

  switch (stepId) {
    case 'welcome':
      return <WelcomeStep />
    case 'database':
      return <DatabaseStep bind={bind} />
    case 'redis':
      return <RedisStep bind={bind} />
    case 'security':
      return <SecurityStep bind={bind} />
    case 'ai':
      return <AIStep bind={bind} data={data} setData={setData} />
    case 'storage':
      return <StorageStep bind={bind} />
    case 'admin':
      return <AdminStep bind={bind} />
    case 'complete':
      return <CompleteStep />
    default:
      return <p>{t('Unknown step')}</p>
  }
}

function StepLayout({
  title,
  description,
  children,
}: {
  title: string
  description: string
  children: React.ReactNode
}) {
  return (
    <div className="space-y-5">
      <div>
        <h3 className="text-xl font-semibold tracking-tight">{title}</h3>
        <p className="mt-1 text-sm text-muted-foreground">{description}</p>
      </div>
      <div className="space-y-4">{children}</div>
    </div>
  )
}

function FieldRow({
  label,
  hint,
  children,
}: {
  label: string
  hint?: string
  children: React.ReactNode
}) {
  return (
    <div className="space-y-1.5">
      <label className="text-sm font-medium">{label}</label>
      {children}
      {hint && <p className="text-xs text-muted-foreground">{hint}</p>}
    </div>
  )
}

function WelcomeStep() {
  const { t } = useLanguage()
  const items = [
    'Database connection (PostgreSQL)',
    'Redis for caching & rate limiting',
    'Security (JWT, CORS, rate limits)',
    'AI model routing (9router)',
    'Storage paths',
    'Admin account',
  ]
  return (
    <StepLayout
      title={t('Welcome aboard')}
      description={t('This wizard walks you through the initial setup. All required components are bundled — no extra downloads needed.')}
    >
      <div className="grid gap-2 sm:grid-cols-2">
        {items.map((label) => (
          <div
            key={label}
            className="flex items-center gap-2 rounded-2xl border bg-card px-3 py-2.5 text-sm"
          >
            <span className="grid h-7 w-7 flex-shrink-0 place-items-center rounded-full bg-primary/10 text-primary">
              <Sparkles className="h-3.5 w-3.5" />
            </span>
            <span>{t(label)}</span>
          </div>
        ))}
      </div>
    </StepLayout>
  )
}

function DatabaseStep({ bind }: { bind: (key: string) => any }) {
  const { t } = useLanguage()
  return (
    <StepLayout
      title={t('Database')}
      description={t('Configure your PostgreSQL connection. Defaults work for local development.')}
    >
      <FieldRow label={t('Connection URL')} hint={t('Format: postgresql+asyncpg://user:pass@host:port/db')}>
        <Input {...bind('databaseUrl')} />
      </FieldRow>
    </StepLayout>
  )
}

function RedisStep({ bind }: { bind: (key: string) => any }) {
  const { t } = useLanguage()
  return (
    <StepLayout
      title={t('Redis')}
      description={t('Used for caching and rate limiting.')}
    >
      <FieldRow label={t('Connection URL')}>
        <Input {...bind('redisUrl')} />
      </FieldRow>
    </StepLayout>
  )
}

function SecurityStep({ bind }: { bind: (key: string) => any }) {
  const { t } = useLanguage()
  return (
    <StepLayout
      title={t('Security')}
      description={t('A JWT secret will be auto-generated. Review the CORS origins carefully.')}
    >
      <FieldRow label={t('JWT Secret')} hint={t('A secure random secret will be generated for you.')}>
        <Input defaultValue={t('Auto-generated')} disabled />
      </FieldRow>
      <FieldRow label={t('CORS Origins')} hint={t('Comma-separated list of allowed origins.')}>
        <Input {...bind('corsOrigins')} />
      </FieldRow>
    </StepLayout>
  )
}

function AIStep({
  bind,
  data,
  setData,
}: {
  bind: (key: string) => any
  data: Record<string, string>
  setData: Dispatch<SetStateAction<Record<string, string>>>
}) {
  const { t } = useLanguage()
  const mode = data.aiMode === 'custom' ? 'custom' : '9router'
  return (
    <StepLayout
      title={t('AI Models')}
      description={t('Choose the model connection every Agent engine shares.')}
    >
      <div className="grid gap-2 sm:grid-cols-2">
        {(['9router', 'custom'] as const).map((option) => (
          <button
            key={option}
            type="button"
            onClick={() => setData((prev) => ({ ...prev, aiMode: option }))}
            className={cn(
              'rounded-2xl border px-4 py-3 text-left transition-colors',
              mode === option ? 'border-primary bg-primary/10' : 'bg-card hover:bg-accent',
            )}
          >
            <span className="block text-sm font-medium">
              {option === '9router' ? t('Built-in 9router') : t('Custom endpoint')}
            </span>
            <span className="mt-0.5 block text-xs text-muted-foreground">
              {option === '9router'
                ? t('Managed router bundled with the stack')
                : t('Any OpenAI-compatible endpoint')}
            </span>
          </button>
        ))}
      </div>
      <FieldRow label={t('Endpoint')}>
        <Input {...bind('routerEndpoint')} />
      </FieldRow>
      {mode === 'custom' && (
        <FieldRow
          label={t('API Key')}
          hint={t('Stored in ai.yaml; you can also change it later in Configuration.')}
        >
          <Input type="password" {...bind('aiApiKey')} />
        </FieldRow>
      )}
    </StepLayout>
  )
}

function StorageStep({ bind }: { bind: (key: string) => any }) {
  const { t } = useLanguage()
  return (
    <StepLayout title={t('Storage')} description={t('Configure on-disk paths for data and assets.')}>
      <FieldRow label={t('Data Directory')}>
        <Input {...bind('dataDir')} />
      </FieldRow>
      <FieldRow label={t('Assets Directory')}>
        <Input {...bind('assetsDir')} />
      </FieldRow>
    </StepLayout>
  )
}

function AdminStep({ bind }: { bind: (key: string) => any }) {
  const { t } = useLanguage()
  return (
    <StepLayout
      title={t('Admin account')}
      description={t('Create the first administrator account.')}
    >
      <FieldRow label={t('Email')}>
        <Input type="email" placeholder={t('admin@example.com')} {...bind('adminEmail')} />
      </FieldRow>
      <FieldRow label={t('Password')}>
        <Input type="password" placeholder={t('At least 8 characters')} {...bind('adminPassword')} />
      </FieldRow>
    </StepLayout>
  )
}

function CompleteStep() {
  const { t } = useLanguage()
  return (
    <div className="space-y-5 text-center">
      <div className="mx-auto grid h-16 w-16 place-items-center rounded-2xl bg-[hsl(var(--success)/0.12)] text-[hsl(var(--success))]">
        <PartyPopper className="h-7 w-7" />
      </div>
      <div>
        <h3 className="text-2xl font-bold tracking-tight">{t("You're all set!")}</h3>
        <p className="mt-2 text-sm text-muted-foreground">
          {t('Click Finish setup to complete the onboarding process and run a final preflight check.')}
        </p>
      </div>
      <div className="mx-auto max-w-md rounded-2xl border bg-card p-4 text-left">
        <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
          {t('What happens next')}
        </p>
        <ul className="mt-2 space-y-1.5 text-sm">
          <li className="flex items-center gap-2">
            <Check className="h-4 w-4 text-[hsl(var(--success))]" />
            {t('Configuration files are saved to disk')}
          </li>
          <li className="flex items-center gap-2">
            <Check className="h-4 w-4 text-[hsl(var(--success))]" />
            {t('Connectivity checks run against each service')}
          </li>
          <li className="flex items-center gap-2">
            <Check className="h-4 w-4 text-[hsl(var(--success))]" />
            {t("You're taken to the dashboard")}
          </li>
        </ul>
      </div>
    </div>
  )
}
