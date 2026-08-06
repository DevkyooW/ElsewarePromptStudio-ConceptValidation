import { useRef, useState } from 'react'
import { Download, RotateCcw, Upload } from 'lucide-react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/Card'
import { Button } from '@/components/ui/Button'
import { Input } from '@/components/ui/Input'
import { useAuthStore } from '@/stores/authStore'
import { exportMyPreferences, importMyPreferences, resetMyPreferences, updateMyPreferences } from '@/api/auth'
import { exportAllPreferences, importAllPreferences, resetAllPreferences } from '@/api/users'
import { useLanguage } from '@/i18n/LanguageProvider'

function downloadBackup(data: unknown, filename: string) {
  const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' })
  const url = URL.createObjectURL(blob)
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = filename
  anchor.click()
  URL.revokeObjectURL(url)
}

async function readBackup(file: File) { return JSON.parse(await file.text()) }

function confirmSecretExport(t: (key: string) => string) {
  const include = window.confirm(t('Include API keys in this backup? Choose Cancel to export without keys.'))
  return include && window.confirm(t('API keys will be stored in readable text. Only continue if you can protect this backup file.'))
}

export function AccountPreferences() {
  const { t } = useLanguage()
  const user = useAuthStore((state) => state.user)
  const setUser = useAuthStore((state) => state.setUser)
  const personalImport = useRef<HTMLInputElement>(null)
  const adminImport = useRef<HTMLInputElement>(null)
  const [message, setMessage] = useState<string | null>(null)
  if (!user) return null
  const preferences = user.preferences

  const updateProvider = async (next: Partial<typeof preferences>) => {
    try {
      const result = await updateMyPreferences(next)
      setUser(result.user)
      setMessage(t('Account preferences saved'))
    } catch { setMessage(t('Unable to save account preferences')) }
  }
  const exportOwn = async () => {
    const includeSecrets = confirmSecretExport(t)
    downloadBackup(await exportMyPreferences(includeSecrets), 'elseware-account-preferences.json')
  }
  const exportAll = async () => {
    const includeSecrets = confirmSecretExport(t)
    downloadBackup(await exportAllPreferences(includeSecrets), 'elseware-all-account-preferences.json')
  }
  const importOwn = async (file?: File) => {
    if (!file) return
    try {
      const result = await importMyPreferences(await readBackup(file))
      setUser({ ...user, preferences: result.preferences })
      setMessage(t('Preferences imported'))
    } catch { setMessage(t('Invalid preference backup')) }
  }
  const resetOwn = async () => {
    if (!window.confirm(t('Reset your account preferences?'))) return
    const result = await resetMyPreferences()
    setUser({ ...user, preferences: result.preferences })
    setMessage(t('Preferences reset'))
  }
  const importAll = async (file?: File) => {
    if (!file) return
    try {
      const result = await importAllPreferences(await readBackup(file))
      setMessage(t('Imported preferences for {count} accounts', { count: result.updated }))
    } catch { setMessage(t('Invalid preference backup')) }
  }
  const resetAll = async () => {
    if (!window.confirm(t('Reset preferences for every account?'))) return
    try {
      const result = await resetAllPreferences()
      setMessage(t('Reset preferences for {count} accounts', { count: result.updated }))
    } catch { setMessage(t('Unable to reset account preferences')) }
  }

  return <div className="space-y-6">
    <Card><CardHeader><CardTitle>{t('Account preferences')}</CardTitle></CardHeader><CardContent className="space-y-4">
      <div className="grid gap-3 md:grid-cols-2">
        <label className="space-y-1.5 text-sm font-medium"><span>{t('Preferred AI provider')}</span><select className="h-10 w-full rounded-xl border bg-background px-3" value={preferences.ai_provider_mode} onChange={(event) => updateProvider({ ai_provider_mode: event.target.value as '9router' | 'custom' })}><option value="9router">9Router</option><option value="custom">{t('Custom provider')}</option></select></label>
        {preferences.ai_provider_mode === 'custom' && <><label className="space-y-1.5 text-sm font-medium"><span>{t('Protocol')}</span><select className="h-10 w-full rounded-xl border bg-background px-3" value={preferences.custom_provider_protocol} onChange={(event) => updateProvider({ custom_provider_protocol: event.target.value as 'openai' | 'anthropic' })}><option value="openai">OpenAI</option><option value="anthropic">Anthropic</option></select></label><label className="space-y-1.5 text-sm font-medium md:col-span-2"><span>{t('Custom provider endpoint')}</span><Input value={preferences.custom_provider_endpoint} placeholder="https://api.example.com/v1" onBlur={(event) => updateProvider({ custom_provider_endpoint: event.target.value })} onChange={(event) => setUser({ ...user, preferences: { ...preferences, custom_provider_endpoint: event.target.value } })} /></label><label className="space-y-1.5 text-sm font-medium md:col-span-2"><span>{t('Custom provider API key')}</span><Input type="password" value={preferences.custom_provider_api_key} onBlur={(event) => updateProvider({ custom_provider_api_key: event.target.value })} onChange={(event) => setUser({ ...user, preferences: { ...preferences, custom_provider_api_key: event.target.value } })} /></label></>}
      </div>
      <div className="space-y-3">
        <label className="space-y-1.5 text-sm font-medium"><span>{t('Image generation model')}</span><select className="h-10 w-full rounded-xl border bg-background px-3" value={preferences.imagegen_mode ?? 'default'} onChange={(event) => updateProvider({ imagegen_mode: event.target.value as 'default' | 'custom' })}><option value="default">{t('Use admin default')}</option><option value="custom">{t('Custom provider')}</option></select></label>
        {(preferences.imagegen_mode ?? 'default') === 'custom' && <div className="grid gap-3 md:grid-cols-2"><label className="space-y-1.5 text-sm font-medium md:col-span-2"><span>{t('Custom image endpoint')}</span><Input value={preferences.imagegen_endpoint ?? ''} placeholder="https://image.example.com/v1" onBlur={(event) => updateProvider({ imagegen_endpoint: event.target.value })} onChange={(event) => setUser({ ...user, preferences: { ...preferences, imagegen_endpoint: event.target.value } })} /></label><label className="space-y-1.5 text-sm font-medium"><span>{t('Custom image API key')}</span><Input type="password" value={preferences.imagegen_api_key ?? ''} onBlur={(event) => updateProvider({ imagegen_api_key: event.target.value })} onChange={(event) => setUser({ ...user, preferences: { ...preferences, imagegen_api_key: event.target.value } })} /></label><label className="space-y-1.5 text-sm font-medium"><span>{t('Custom image model name')}</span><Input value={preferences.imagegen_model ?? ''} placeholder="nano-banana" onBlur={(event) => updateProvider({ imagegen_model: event.target.value })} onChange={(event) => setUser({ ...user, preferences: { ...preferences, imagegen_model: event.target.value } })} /></label></div>}
        <p className="text-xs text-muted-foreground">{t('Overrides the admin default image model used for VFX draft generation.')}</p>
      </div>
      <p className="text-xs text-muted-foreground">{t('API keys are excluded from backups unless you explicitly confirm their inclusion.')}</p>
      <div className="flex flex-wrap gap-2"><Button variant="outline" onClick={exportOwn}><Download />{t('Export preferences')}</Button><Button variant="outline" onClick={() => personalImport.current?.click()}><Upload />{t('Import preferences')}</Button><Button variant="outline" onClick={resetOwn}><RotateCcw />{t('Reset preferences')}</Button><input ref={personalImport} className="hidden" type="file" accept="application/json,.json" onChange={(event) => importOwn(event.target.files?.[0])} /></div>
      {message && <p className="text-sm text-muted-foreground">{message}</p>}
    </CardContent></Card>
    {user.is_system_admin && <Card><CardHeader><CardTitle>{t('Administrator preference management')}</CardTitle></CardHeader><CardContent className="space-y-3"><p className="text-sm text-muted-foreground">{t('Export, import, or reset appearance and provider preferences for all accounts.')}</p><div className="flex flex-wrap gap-2"><Button variant="outline" onClick={exportAll}><Download />{t('Export all preferences')}</Button><Button variant="outline" onClick={() => adminImport.current?.click()}><Upload />{t('Import all preferences')}</Button><Button variant="outline" onClick={resetAll}><RotateCcw />{t('Reset all preferences')}</Button><input ref={adminImport} className="hidden" type="file" accept="application/json,.json" onChange={(event) => importAll(event.target.files?.[0])} /></div></CardContent></Card>}
  </div>
}
