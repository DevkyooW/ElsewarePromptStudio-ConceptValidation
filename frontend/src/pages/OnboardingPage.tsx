import { OnboardWizard } from '@/components/onboard/OnboardWizard'
import { useAppStore } from '@/stores/appStore'
import { ThemeToggle } from '@/components/theme/ThemeToggle'
import { LanguageToggle } from '@/components/i18n/LanguageToggle'
import { useLanguage } from '@/i18n/LanguageProvider'
import { Sparkles } from 'lucide-react'

export function OnboardingPage() {
  const { setOnboarded } = useAppStore()
  const { t } = useLanguage()

  function handleComplete() {
    setOnboarded(true)
  }

  return (
    <div className="relative flex min-h-screen flex-col items-center justify-center overflow-hidden bg-background p-6">
      {/* Decorative background */}
      <div className="pointer-events-none absolute inset-0 -z-10">
        <div className="absolute -top-32 left-1/2 h-[480px] w-[840px] -translate-x-1/2 rounded-full bg-brand-gradient opacity-25 blur-3xl" />
        <div className="absolute bottom-0 right-0 h-72 w-72 rounded-full bg-[hsl(var(--brand-300))] opacity-20 blur-3xl dark:opacity-10" />
      </div>

      {/* Theme toggle in corner */}
      <div className="absolute right-6 top-6">
        <div className="flex gap-2"><LanguageToggle /><ThemeToggle /></div>
      </div>

      <div className="w-full max-w-2xl">
        <div className="mb-10 flex flex-col items-center text-center">
          <div className="bg-brand-gradient mb-5 grid h-14 w-14 place-items-center rounded-2xl shadow-lg">
            <Sparkles className="h-6 w-6 text-white" />
          </div>
          <h1 className="text-3xl font-bold tracking-tight md:text-4xl">
            Elseware Prompt Studio
          </h1>
          <p className="mt-2 text-sm text-muted-foreground md:text-base">
            {t("Initial setup — let's get your system ready.")}
          </p>
        </div>
        <OnboardWizard onComplete={handleComplete} />
      </div>
    </div>
  )
}
