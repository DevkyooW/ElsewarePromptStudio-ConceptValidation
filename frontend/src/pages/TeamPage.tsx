import { FormEvent, useEffect, useState, type ReactNode } from 'react'
import { Badge } from '@/components/ui/Badge'
import { Button } from '@/components/ui/Button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/Card'
import { Input } from '@/components/ui/Input'
import { createUser, deleteUser, issuePasswordResetToken, listPasswordResetTokens, listUsers, revokePasswordResetToken, updateUser, type PasswordResetToken } from '@/api/users'
import { updateMyNickname, type User } from '@/api/auth'
import { useAuthStore } from '@/stores/authStore'
import { useLanguage } from '@/i18n/LanguageProvider'

const emptyDraft = { email: '', nickname: '', password: '', role: 'member' as User['role'], status: 'active' as User['status'], group: '', managed_user_ids: [] as string[], managed_groups: '' }

export function TeamPage() {
  const { t } = useLanguage()
  const { user, setUser } = useAuthStore()
  const [users, setUsers] = useState<User[]>([])
  const [tokens, setTokens] = useState<PasswordResetToken[]>([])
  const [editing, setEditing] = useState<User | null>(null)
  const [creating, setCreating] = useState(false)
  const [revealedToken, setRevealedToken] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  async function load() {
    if (user?.role !== 'admin') return
    const [nextUsers, nextTokens] = await Promise.all([listUsers(), listPasswordResetTokens()])
    setUsers(nextUsers); setTokens(nextTokens)
  }
  useEffect(() => { load().catch((err: any) => setError(err.response?.data?.detail || t('Unable to load user management'))) }, [user?.role])

  async function issue(target: User) {
    setError(null)
    try { setRevealedToken((await issuePasswordResetToken(target.user_id)).token || null); await load() }
    catch (err: any) { setError(err.response?.data?.detail || t('Unable to issue reset token')) }
  }
  async function revoke(tokenId: string) {
    try { await revokePasswordResetToken(tokenId); await load() } catch (err: any) { setError(err.response?.data?.detail || t('Unable to revoke reset token')) }
  }
  async function remove(target: User) {
    if (!window.confirm(t('Delete user {name}?', { name: target.nickname }))) return
    try { await deleteUser(target.user_id); await load() } catch (err: any) { setError(err.response?.data?.detail || t('Unable to delete user')) }
  }

  if (user?.role !== 'admin') return <div className="space-y-6"><ProfileSettings user={user} onUpdated={setUser} /><Card><CardContent className="py-12 text-center text-sm text-muted-foreground">{t('Team administration is available to administrators.')}</CardContent></Card></div>

  return <div className="space-y-6">
    <section className="flex flex-wrap items-end justify-between gap-3"><div><h1 className="text-3xl font-bold">{t('User management')}</h1><p className="mt-1 text-sm text-muted-foreground">{t('Manage accounts, administrator scopes, and password reset keys.')}</p></div>{user.is_system_admin && <Button onClick={() => setCreating(true)}>{t('Create account')}</Button>}</section>
    <ProfileSettings user={user} onUpdated={setUser} />
    {error && <div className="border border-destructive/30 bg-destructive/10 p-3 text-sm text-destructive">{error}</div>}
    <Card><CardHeader><CardTitle>{t('Accounts')}</CardTitle></CardHeader><CardContent className="space-y-2">{users.map((account) => <div key={account.user_id} className="flex flex-wrap items-center justify-between gap-3 border p-3"><div><div className="font-semibold">{account.nickname}</div><div className="text-sm text-muted-foreground">{account.username} · {account.email}{account.group ? ` · ${account.group}` : ''}</div></div><div className="flex flex-wrap items-center gap-2"><Badge variant={account.is_system_admin ? 'brand' : 'secondary'}>{t(account.is_system_admin ? 'System administrator' : account.role)}</Badge><Badge variant={account.status === 'active' ? 'success' : 'warning'}>{t(account.status)}</Badge>{!account.is_system_admin && account.user_id !== user.user_id && <><Button variant="outline" size="sm" onClick={() => setEditing(account)}>{t('Edit')}</Button>{user.is_system_admin && <Button variant="outline" size="sm" onClick={() => remove(account)}>{t('Delete')}</Button>}</>}</div></div>)}</CardContent></Card>
    <Card><CardHeader><CardTitle>{t('Password reset tokens')}</CardTitle></CardHeader><CardContent className="space-y-2">{tokens.length === 0 ? <p className="text-sm text-muted-foreground">{t('No password reset tokens.')}</p> : tokens.map((token) => { const target = users.find((item) => item.user_id === token.user_id); const state = token.used_at ? t('Used') : token.revoked_at ? t('Revoked') : new Date(token.expires_at) < new Date() ? t('Expired') : t('Active'); return <div key={token.token_id} className="flex flex-wrap items-center justify-between gap-3 border p-3 text-sm"><div><b>{target?.nickname || t('Managed user')}</b><span className="ml-2 text-muted-foreground">{state} · {t('Expires')} {new Date(token.expires_at).toLocaleString()}</span></div>{state === t('Active') && <Button size="sm" variant="outline" onClick={() => revoke(token.token_id)}>{t('Revoke')}</Button>}</div> })}</CardContent></Card>
    {(creating || editing) && <UserDialog user={editing} users={users} isSystemAdmin={Boolean(user.is_system_admin)} onClose={() => { setCreating(false); setEditing(null) }} onSaved={async () => { setCreating(false); setEditing(null); await load() }} onIssue={issue} />}
    {revealedToken && <TokenDialog token={revealedToken} onClose={() => setRevealedToken(null)} />}
  </div>
}

function UserDialog({ user, users, isSystemAdmin, onClose, onSaved, onIssue }: { user: User | null; users: User[]; isSystemAdmin: boolean; onClose: () => void; onSaved: () => Promise<void>; onIssue: (user: User) => Promise<void> }) {
  const { t } = useLanguage(); const [draft, setDraft] = useState(user ? { email: user.email, nickname: user.nickname, password: '', role: user.role, status: user.status, group: user.group || '', managed_user_ids: user.managed_user_ids || [], managed_groups: (user.managed_groups || []).join(', ') } : emptyDraft); const [error, setError] = useState<string | null>(null)
  async function submit(event: FormEvent) { event.preventDefault(); setError(null); try { if (user) await updateUser(user.user_id, { nickname: draft.nickname, password: draft.password || undefined, status: draft.status, ...(isSystemAdmin ? { role: draft.role, group: draft.group, managed_user_ids: draft.managed_user_ids, managed_groups: draft.managed_groups.split(',').map((item) => item.trim()).filter(Boolean) } : {}) }); else await createUser({ email: draft.email, name: draft.nickname, nickname: draft.nickname, password: draft.password, role: draft.role, group: draft.group }); await onSaved() } catch (err: any) { setError(err.response?.data?.detail || t('Unable to save user')) } }
  return <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4"><Card className="max-h-[90vh] w-full max-w-xl overflow-y-auto"><CardHeader><CardTitle>{t(user ? 'Edit user' : 'Create account')}</CardTitle></CardHeader><CardContent><form className="space-y-4" onSubmit={submit}>{error && <p className="text-sm text-destructive">{error}</p>}<Field label={t('Email')}><Input type="email" disabled={Boolean(user)} value={draft.email} onChange={(e) => setDraft({ ...draft, email: e.target.value })} required /></Field><Field label={t('Nickname')}><Input value={draft.nickname} onChange={(e) => setDraft({ ...draft, nickname: e.target.value })} required /></Field><Field label={t(user ? 'New password (optional)' : 'Temporary password')}><Input type="password" value={draft.password} onChange={(e) => setDraft({ ...draft, password: e.target.value })} required={!user} minLength={8} /></Field>{user && <Button type="button" variant="outline" onClick={() => onIssue(user)}>{t('Generate reset token')}</Button>}{user && <Field label={t('Account status')}><select className="h-10 w-full border bg-background px-3 text-sm" value={draft.status} onChange={(e) => setDraft({ ...draft, status: e.target.value as User['status'] })}><option value="active">{t('active')}</option><option value="disabled">{t('disabled')}</option></select></Field>}{isSystemAdmin && !user?.is_system_admin && <><Field label={t('Role')}><select className="h-10 w-full border bg-background px-3 text-sm" value={draft.role} onChange={(e) => setDraft({ ...draft, role: e.target.value as User['role'] })}><option value="member">{t('Member')}</option><option value="viewer">{t('Viewer')}</option><option value="admin">{t('Admin')}</option></select></Field><Field label={t('User group')}><Input value={draft.group} onChange={(e) => setDraft({ ...draft, group: e.target.value })} /></Field>{draft.role === 'admin' && user && <><p className="text-sm font-medium">{t('Managed users')}</p><div className="max-h-36 space-y-2 overflow-y-auto border p-3">{users.filter((item) => item.user_id !== user.user_id && !item.is_system_admin && item.role !== 'admin').map((item) => <label className="flex items-center gap-2 text-sm" key={item.user_id}><input type="checkbox" checked={draft.managed_user_ids.includes(item.user_id)} onChange={(e) => setDraft({ ...draft, managed_user_ids: e.target.checked ? [...draft.managed_user_ids, item.user_id] : draft.managed_user_ids.filter((id) => id !== item.user_id) })} />{item.nickname} ({item.username})</label>)}</div><Field label={t('Managed user groups')}><Input value={draft.managed_groups} onChange={(e) => setDraft({ ...draft, managed_groups: e.target.value })} placeholder={t('Separate groups with commas')} /></Field></>}</>}<div className="flex justify-end gap-2"><Button type="button" variant="outline" onClick={onClose}>{t('Cancel')}</Button><Button>{t('Save')}</Button></div></form></CardContent></Card></div>
}
function Field({ label, children }: { label: string; children: ReactNode }) { return <label className="block space-y-1.5 text-sm font-medium"><span>{label}</span>{children}</label> }
function TokenDialog({ token, onClose }: { token: string; onClose: () => void }) { const { t } = useLanguage(); async function copy() { await navigator.clipboard.writeText(token) } return <div className="fixed inset-0 z-[60] flex items-center justify-center bg-black/40 p-4"><Card className="w-full max-w-md"><CardHeader><CardTitle>{t('Password reset key')}</CardTitle></CardHeader><CardContent className="space-y-4"><p className="text-sm text-muted-foreground">{t('Copy this key now. It will never be shown again.')}</p><code className="block break-all border bg-muted p-3 text-center text-lg font-bold tracking-widest">{token}</code><div className="flex justify-end gap-2"><Button variant="outline" onClick={copy}>{t('Copy')}</Button><Button onClick={onClose}>{t('Done')}</Button></div></CardContent></Card></div> }
function ProfileSettings({ user, onUpdated }: { user: User | null; onUpdated: (user: User | null) => void }) { const { t } = useLanguage(); const [nickname, setNickname] = useState(user?.nickname || ''); if (!user) return null; async function save(event: FormEvent) { event.preventDefault(); onUpdated(await updateMyNickname(nickname)) } return <Card><CardHeader><CardTitle>{t('Profile')}</CardTitle></CardHeader><CardContent><form className="flex flex-col gap-3 sm:flex-row sm:items-end" onSubmit={save}><Field label={t('Nickname')}><Input value={nickname} onChange={(event) => setNickname(event.target.value)} /></Field><Field label={t('Username')}><Input value={user.username} disabled /></Field><Button>{t('Save nickname')}</Button></form></CardContent></Card> }
