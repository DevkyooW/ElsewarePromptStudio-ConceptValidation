import { FormEvent, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Button } from '@/components/ui/Button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/Card'
import { Input } from '@/components/ui/Input'
import { ThemeToggle } from '@/components/theme/ThemeToggle'
import { login, register } from '@/api/auth'
import { useAuthStore } from '@/stores/authStore'
import { Sparkles } from 'lucide-react'

export function AuthPage({ mode }: { mode: 'login' | 'register' }) {
  const navigate = useNavigate()
  const { setSession } = useAuthStore()
  const [email, setEmail] = useState('')
  const [name, setName] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)

  async function handleSubmit(e: FormEvent) {
    e.preventDefault()
    setLoading(true)
    setError(null)
    try {
      const result =
        mode === 'login'
          ? await login(email, password)
          : await register(email, password, name)
      setSession(result.access_token, result.user)
      navigate('/')
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Authentication failed')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="relative flex min-h-screen items-center justify-center bg-background p-6">
      <div className="absolute right-6 top-6">
        <ThemeToggle />
      </div>
      <Card className="w-full max-w-md shadow-[var(--shadow-floating)]">
        <CardHeader className="items-center text-center">
          <div className="bg-brand-gradient mb-3 grid h-12 w-12 place-items-center rounded-2xl">
            <Sparkles className="h-5 w-5 text-white" />
          </div>
          <CardTitle>
            {mode === 'login' ? 'Sign in' : 'Create account'}
          </CardTitle>
          <p className="text-sm text-muted-foreground">
            {mode === 'login'
              ? 'Continue to Elseware Prompt Studio.'
              : 'Self-register to join the workspace.'}
          </p>
        </CardHeader>
        <CardContent>
          <form className="space-y-4" onSubmit={handleSubmit}>
            {error && (
              <div className="rounded-2xl border border-destructive/30 bg-destructive/10 p-3 text-sm text-destructive">
                {error}
              </div>
            )}
            {mode === 'register' && (
              <div className="space-y-1.5">
                <label className="text-sm font-medium">Name</label>
                <Input value={name} onChange={(e) => setName(e.target.value)} />
              </div>
            )}
            <div className="space-y-1.5">
              <label className="text-sm font-medium">Email</label>
              <Input
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
              />
            </div>
            <div className="space-y-1.5">
              <label className="text-sm font-medium">Password</label>
              <Input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
                minLength={8}
              />
            </div>
            <Button className="w-full" size="lg" disabled={loading}>
              {loading ? 'Please wait...' : mode === 'login' ? 'Sign in' : 'Create account'}
            </Button>
          </form>
          <div className="mt-5 flex items-center justify-between text-sm">
            {mode === 'login' ? (
              <>
                <Link className="text-primary hover:underline" to="/register">
                  Create account
                </Link>
                <Link className="text-muted-foreground hover:text-foreground" to="/forgot-password">
                  Forgot password
                </Link>
              </>
            ) : (
              <Link className="text-primary hover:underline" to="/login">
                Already have an account?
              </Link>
            )}
          </div>
        </CardContent>
      </Card>
    </div>
  )
}
