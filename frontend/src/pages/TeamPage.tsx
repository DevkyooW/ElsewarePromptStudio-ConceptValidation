import { FormEvent, useEffect, useState } from 'react'
import { Badge } from '@/components/ui/Badge'
import { Button } from '@/components/ui/Button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/Card'
import { Input } from '@/components/ui/Input'
import { createUser, listUsers, updateUser } from '@/api/users'
import { updateMyNickname, type User } from '@/api/auth'
import { useAuthStore } from '@/stores/authStore'
import { useLanguage } from '@/i18n/LanguageProvider'

export function TeamPage() {
  const { t } = useLanguage()
  const { user, setUser } = useAuthStore()
  const [users, setUsers] = useState<User[]>([])
  const [email, setEmail] = useState('')
  const [name, setName] = useState('')
  const [password, setPassword] = useState('')
  const [role, setRole] = useState<'admin' | 'member' | 'viewer'>('member')
  const [error, setError] = useState<string | null>(null)

  async function load() {
    if (user?.role === 'admin') {
      setUsers(await listUsers())
    }
  }

  useEffect(() => {
    load()
  }, [user?.role])

  async function handleCreate(e: FormEvent) {
    e.preventDefault()
    setError(null)
    try {
      await createUser({ email, name, password, role })
      setEmail('')
      setName('')
      setPassword('')
      await load()
    } catch (err: any) {
      setError(err.response?.data?.detail || t('Failed to create user'))
    }
  }

  async function changeStatus(target: User, status: 'active' | 'disabled') {
    await updateUser(target.user_id, { status })
    await load()
  }

  if (user?.role !== 'admin') {
    return (
      <div className="space-y-6">
        <ProfileSettings user={user} onUpdated={setUser} />
        <Card><CardContent className="py-12 text-center text-sm text-muted-foreground">{t('Team administration is available to administrators.')}</CardContent></Card>
      </div>
    )
  }

  return (
    <div className="space-y-8">
      <section>
        <h1 className="text-3xl font-bold tracking-tight">{t('Team')}</h1>
        <p className="mt-1 text-sm text-muted-foreground">
          {t('Manage administrators, members, and read-only viewers.')}
        </p>
      </section>
      <ProfileSettings user={user} onUpdated={setUser} />
      {error && <div className="rounded-2xl border border-destructive/30 bg-destructive/10 p-3 text-sm text-destructive">{error}</div>}
      <div className="grid gap-6 lg:grid-cols-[1fr_360px]">
        <Card>
          <CardHeader>
            <CardTitle>{t('Accounts')}</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {users.map((account) => (
              <div key={account.user_id} className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border p-4">
                <div>
                  <div className="font-semibold">{account.name || account.email}</div>
                  <div className="text-sm text-muted-foreground">{account.email}</div>
                </div>
                <div className="flex items-center gap-2">
                  <Badge variant={account.role === 'admin' ? 'brand' : 'secondary'}>{t(account.role)}</Badge>
                  <Badge variant={account.status === 'active' ? 'success' : 'warning'}>{t(account.status)}</Badge>
                  {account.user_id !== user?.user_id && (
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => changeStatus(account, account.status === 'active' ? 'disabled' : 'active')}
                    >
                      {account.status === 'active' ? t('Disable') : t('Activate')}
                    </Button>
                  )}
                </div>
              </div>
            ))}
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>{t('Create account')}</CardTitle>
          </CardHeader>
          <CardContent>
            <form className="space-y-4" onSubmit={handleCreate}>
              <Input placeholder={t('Nickname')} value={name} onChange={(e) => setName(e.target.value)} />
              <Input type="email" placeholder={t('Email')} value={email} onChange={(e) => setEmail(e.target.value)} required />
              <Input type="password" placeholder={t('Temporary password')} value={password} onChange={(e) => setPassword(e.target.value)} required minLength={8} />
              <select className="h-10 w-full rounded-xl border bg-background px-3 text-sm" value={role} onChange={(e) => setRole(e.target.value as typeof role)}>
                <option value="member">{t('Member')}</option>
                <option value="viewer">{t('Viewer')}</option>
                <option value="admin">{t('Admin')}</option>
              </select>
              <Button className="w-full">{t('Create member')}</Button>
            </form>
          </CardContent>
        </Card>
      </div>
    </div>
  )
}

function ProfileSettings({ user, onUpdated }: { user: User | null; onUpdated: (user: User | null) => void }) {
  const { t } = useLanguage()
  const [nickname, setNickname] = useState(user?.nickname || user?.name || '')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)
  if (!user) return null
  async function save(event: FormEvent) {
    event.preventDefault(); setSaving(true); setError(null)
    try { onUpdated(await updateMyNickname(nickname)) } catch (err: any) { setError(err.response?.data?.detail || t('Failed to update nickname')) } finally { setSaving(false) }
  }
  return <Card><CardHeader><CardTitle>{t('Profile')}</CardTitle></CardHeader><CardContent><form className="flex flex-col gap-3 sm:flex-row sm:items-end" onSubmit={save}><div className="min-w-0 flex-1"><label className="mb-1.5 block text-sm font-medium">{t('Nickname')}</label><Input value={nickname} onChange={(event) => setNickname(event.target.value)} placeholder={user.username} /></div><div className="min-w-0 flex-1"><label className="mb-1.5 block text-sm font-medium">{t('Username')}</label><Input value={user.username} disabled /></div><Button disabled={saving}>{saving ? t('Saving…') : t('Save nickname')}</Button></form>{error && <p className="mt-2 text-sm text-destructive">{error}</p>}</CardContent></Card>
}
