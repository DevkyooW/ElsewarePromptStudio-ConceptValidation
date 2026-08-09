import { FormEvent, useState } from 'react'
import { Link } from 'react-router-dom'
import { Button } from '@/components/ui/Button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/Card'
import { Input } from '@/components/ui/Input'
import { resetPassword } from '@/api/auth'
import { LanguageToggle } from '@/components/i18n/LanguageToggle'
import { useLanguage } from '@/i18n/LanguageProvider'

export function ForgotPasswordPage() {
  const [email, setEmail] = useState('')
  const [token, setToken] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [message, setMessage] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const { t } = useLanguage()

  async function applyReset(e: FormEvent) {
    e.preventDefault()
    setError(null)
    try {
      await resetPassword(email, token, newPassword)
      setMessage(t('Password reset. You can sign in now.'))
    } catch (err: any) {
      setError(err.response?.data?.detail || t('Reset failed'))
    }
  }

  return (
    <div className="relative flex min-h-screen items-center justify-center bg-background p-6">
      <div className="absolute right-6 top-6"><LanguageToggle /></div>
      <Card className="w-full max-w-lg shadow-[var(--shadow-floating)]">
        <CardHeader>
          <CardTitle>{t('Recover password')}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-6">
          {message && <div className="rounded-2xl border border-emerald-500/30 bg-emerald-500/10 p-3 text-sm text-emerald-700 dark:text-emerald-400">{message}</div>}
          {error && <div className="rounded-2xl border border-destructive/30 bg-destructive/10 p-3 text-sm text-destructive">{error}</div>}
          <form className="space-y-3" onSubmit={applyReset}>
            <p className="text-sm text-muted-foreground">{t('Ask an administrator for a password reset key, then enter it below.')}</p>
            <label className="text-sm font-medium">{t('Account email')}</label>
            <Input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
            <label className="text-sm font-medium">{t('Reset token')}</label>
            <Input value={token} onChange={(e) => setToken(e.target.value)} required />
            <label className="text-sm font-medium">{t('New password')}</label>
            <Input type="password" value={newPassword} onChange={(e) => setNewPassword(e.target.value)} required minLength={8} />
            <Button className="w-full">{t('Set new password')}</Button>
          </form>
          <Link className="text-sm text-primary hover:underline" to="/login">
            {t('Back to sign in')}
          </Link>
        </CardContent>
      </Card>
    </div>
  )
}
