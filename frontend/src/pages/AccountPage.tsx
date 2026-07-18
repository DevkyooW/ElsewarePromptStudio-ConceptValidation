import { FormEvent, useState } from 'react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/Card'
import { Button } from '@/components/ui/Button'
import { Input } from '@/components/ui/Input'
import { AccountPreferences } from '@/components/account/AccountPreferences'
import { updateMyNickname } from '@/api/auth'
import { useAuthStore } from '@/stores/authStore'
import { useLanguage } from '@/i18n/LanguageProvider'

export function AccountPage() {
  const { t } = useLanguage()
  const user = useAuthStore((state) => state.user)
  const setUser = useAuthStore((state) => state.setUser)
  const [nickname, setNickname] = useState(user?.nickname || '')
  if (!user) return null
  const saveProfile = async (event: FormEvent) => {
    event.preventDefault()
    if (!user.is_system_admin) setUser(await updateMyNickname(nickname))
  }
  return <div className="space-y-6"><section><h1 className="text-3xl font-bold">{t('My account')}</h1><p className="mt-1 text-sm text-muted-foreground">{user.email} · @{user.username}</p></section><Card><CardHeader><CardTitle>{t('Profile')}</CardTitle></CardHeader><CardContent><form className="flex max-w-xl flex-wrap items-end gap-3" onSubmit={saveProfile}><label className="min-w-[220px] flex-1 space-y-1.5 text-sm font-medium"><span>{t('Nickname')}</span><Input value={nickname} disabled={user.is_system_admin} onChange={(event) => setNickname(event.target.value)} /></label>{!user.is_system_admin && <Button>{t('Save nickname')}</Button>}{user.is_system_admin && <p className="pb-2 text-sm text-muted-foreground">{t('System administrator nickname is protected')}</p>}</form></CardContent></Card><AccountPreferences /></div>
}
