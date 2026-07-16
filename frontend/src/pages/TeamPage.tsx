import { FormEvent, useEffect, useState } from 'react'
import { Badge } from '@/components/ui/Badge'
import { Button } from '@/components/ui/Button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/Card'
import { Input } from '@/components/ui/Input'
import { createUser, listUsers, updateUser } from '@/api/users'
import type { User } from '@/api/auth'
import { useAuthStore } from '@/stores/authStore'

export function TeamPage() {
  const { user } = useAuthStore()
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
      setError(err.response?.data?.detail || 'Failed to create user')
    }
  }

  async function changeStatus(target: User, status: 'active' | 'disabled') {
    await updateUser(target.user_id, { status })
    await load()
  }

  if (user?.role !== 'admin') {
    return (
      <Card>
        <CardContent className="py-12 text-center text-sm text-muted-foreground">
          Team administration is available to administrators.
        </CardContent>
      </Card>
    )
  }

  return (
    <div className="space-y-8">
      <section>
        <h1 className="text-3xl font-bold tracking-tight">Team</h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Manage administrators, members, and read-only viewers.
        </p>
      </section>
      {error && <div className="rounded-2xl border border-destructive/30 bg-destructive/10 p-3 text-sm text-destructive">{error}</div>}
      <div className="grid gap-6 lg:grid-cols-[1fr_360px]">
        <Card>
          <CardHeader>
            <CardTitle>Accounts</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {users.map((account) => (
              <div key={account.user_id} className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border p-4">
                <div>
                  <div className="font-semibold">{account.name || account.email}</div>
                  <div className="text-sm text-muted-foreground">{account.email}</div>
                </div>
                <div className="flex items-center gap-2">
                  <Badge variant={account.role === 'admin' ? 'brand' : 'secondary'}>{account.role}</Badge>
                  <Badge variant={account.status === 'active' ? 'success' : 'warning'}>{account.status}</Badge>
                  {account.user_id !== user?.user_id && (
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => changeStatus(account, account.status === 'active' ? 'disabled' : 'active')}
                    >
                      {account.status === 'active' ? 'Disable' : 'Activate'}
                    </Button>
                  )}
                </div>
              </div>
            ))}
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>Create account</CardTitle>
          </CardHeader>
          <CardContent>
            <form className="space-y-4" onSubmit={handleCreate}>
              <Input placeholder="Name" value={name} onChange={(e) => setName(e.target.value)} />
              <Input type="email" placeholder="Email" value={email} onChange={(e) => setEmail(e.target.value)} required />
              <Input type="password" placeholder="Temporary password" value={password} onChange={(e) => setPassword(e.target.value)} required minLength={8} />
              <select className="h-10 w-full rounded-xl border bg-background px-3 text-sm" value={role} onChange={(e) => setRole(e.target.value as typeof role)}>
                <option value="member">Member</option>
                <option value="viewer">Viewer</option>
                <option value="admin">Admin</option>
              </select>
              <Button className="w-full">Create member</Button>
            </form>
          </CardContent>
        </Card>
      </div>
    </div>
  )
}
