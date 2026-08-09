import { useCallback, useEffect, useMemo, useState } from 'react'
import { ChevronDown, Download, ImageIcon, Loader2, RefreshCw } from 'lucide-react'
import { Badge } from '@/components/ui/Badge'
import { Button } from '@/components/ui/Button'
import { Input } from '@/components/ui/Input'
import { fetchImageTaskAsset, getImageTask, listImageTasks, type ImageTask } from '@/api/imageTasks'
import { useLanguage } from '@/i18n/LanguageProvider'
import { useAuthStore } from '@/stores/authStore'

function TaskImage({ task, kind, index, name }: { task: ImageTask; kind: 'reference' | 'output'; index: number; name: string }) {
  const [url, setUrl] = useState('')
  useEffect(() => {
    let objectUrl = ''
    fetchImageTaskAsset(task.task_id, kind, index).then((blob) => { objectUrl = URL.createObjectURL(blob); setUrl(objectUrl) }).catch(() => undefined)
    return () => { if (objectUrl) URL.revokeObjectURL(objectUrl) }
  }, [task.task_id, kind, index])
  async function download() {
    const blob = await fetchImageTaskAsset(task.task_id, kind, index)
    const href = URL.createObjectURL(blob); const link = document.createElement('a'); link.href = href; link.download = name; link.click(); URL.revokeObjectURL(href)
  }
  return <div className="group relative overflow-hidden rounded-xl border bg-muted/20">{url ? <img src={url} alt={name} className="aspect-square w-full object-cover" /> : <div className="grid aspect-square place-items-center"><Loader2 className="animate-spin" /></div>}<Button className="absolute bottom-2 right-2" variant="secondary" size="icon" onClick={download}><Download className="h-4 w-4" /></Button></div>
}

export function ImageTasksPanel() {
  const { t } = useLanguage()
  const userId = useAuthStore((state) => state.user?.user_id)
  const [tasks, setTasks] = useState<ImageTask[]>([])
  const [loadError, setLoadError] = useState('')
  const [query, setQuery] = useState('')
  const [selectedUser, setSelectedUser] = useState('')
  const [selectedModel, setSelectedModel] = useState('')
  const [selectedProvider, setSelectedProvider] = useState('')
  const [fromDate, setFromDate] = useState('')
  const [toDate, setToDate] = useState('')
  const [expanded, setExpanded] = useState<Set<string>>(new Set())
  const load = useCallback(async () => {
    const recentTaskKey = `submitted-image-task-ids:${userId || 'anonymous'}`
    const recentIds = JSON.parse(sessionStorage.getItem(recentTaskKey) || '[]') as string[]
    try {
      const listed = await listImageTasks()
      const known = new Set(listed.map((task) => task.task_id))
      const recovered = await Promise.all(recentIds.filter((id) => !known.has(id)).map((id) => getImageTask(id).catch(() => null)))
      const accessibleRecovered = recovered.filter((task): task is ImageTask => Boolean(task))
      setTasks([...listed, ...accessibleRecovered].sort((a, b) => b.created_at.localeCompare(a.created_at)))
      sessionStorage.setItem(recentTaskKey, JSON.stringify(recentIds.filter((id) => known.has(id) || accessibleRecovered.some((task) => task.task_id === id))))
      setLoadError('')
    } catch (error: any) {
      const recovered = await Promise.all(recentIds.map((id) => getImageTask(id).catch(() => null)))
      const accessibleRecovered = recovered.filter((task): task is ImageTask => Boolean(task))
      if (accessibleRecovered.length) {
        setTasks(accessibleRecovered)
        setLoadError('')
      } else {
        setLoadError(t('Unable to refresh image tasks. Retrying automatically.'))
      }
    }
  }, [t, userId])
  useEffect(() => { load(); const timer = window.setInterval(load, 4000); return () => window.clearInterval(timer) }, [load])
  const users = useMemo(() => Array.from(new Map(tasks.filter((task) => task.submitted_by).map((task) => [task.user_id, task.submitted_by!])).entries()), [tasks])
  const models = useMemo(() => Array.from(new Set(tasks.map((task) => String(task.settings.model_id || '')).filter(Boolean))).sort(), [tasks])
  const providers = useMemo(() => Array.from(tasks.reduce((items, task) => {
    const id = task.provider?.provider_id || String(task.settings.provider_id || '')
    if (id) items.set(id, task.provider?.name || id)
    return items
  }, new Map<string, string>()).entries()).sort((a, b) => a[1].localeCompare(b[1])), [tasks])
  const filteredTasks = useMemo(() => {
    const matches = (task: ImageTask) => {
    const model = String(task.settings.model_id || '')
    const provider = task.provider?.provider_id || String(task.settings.provider_id || '')
    const providerName = task.provider?.name || provider
    const owner = task.submitted_by ? `${task.submitted_by.nickname} ${task.submitted_by.email}` : ''
    const haystack = `${task.task_id} ${task.prompt} ${model} ${provider} ${providerName} ${owner} ${task.status}`.toLowerCase()
    const created = new Date(task.created_at).getTime()
    const afterStart = !fromDate || created >= new Date(`${fromDate}T00:00:00`).getTime()
    const beforeEnd = !toDate || created <= new Date(`${toDate}T23:59:59.999`).getTime()
      return (!query.trim() || haystack.includes(query.trim().toLowerCase())) && (!selectedUser || task.user_id === selectedUser) && (!selectedProvider || provider === selectedProvider) && (!selectedModel || model === selectedModel) && afterStart && beforeEnd
    }
    return tasks.filter((task) => !task.parent_id && (matches(task) || (task.child_ids || []).some((id) => { const child = tasks.find((item) => item.task_id === id); return child ? matches(child) : false })))
  }, [tasks, query, selectedUser, selectedProvider, selectedModel, fromDate, toDate])
  const toggleExpanded = (taskId: string) => setExpanded((current) => { const next = new Set(current); next.has(taskId) ? next.delete(taskId) : next.add(taskId); return next })
  function renderTask(task: ImageTask, nested = false) { return <article key={task.task_id} className={`space-y-4 rounded-2xl border bg-card p-4 shadow-sm ${nested ? 'ml-3 border-l-4 border-l-primary/30 sm:ml-6' : ''}`}>
    <button className="flex w-full flex-wrap items-start gap-2 text-left" onClick={() => toggleExpanded(task.task_id)}><ImageIcon className="mt-0.5 h-5 w-5 text-primary" /><div className="min-w-0 flex-1"><p className="break-words text-sm font-medium">{task.prompt}</p><p className="mt-1 break-all font-mono text-xs text-primary">{t('Task ID')}: {task.task_id}</p><p className="mt-1 text-xs text-muted-foreground">{new Date(task.created_at).toLocaleString()} · {task.task_type === 'group' ? t('Multi-model parent task') : task.model_display || String(task.settings.model_id || '--')}</p>{task.submitted_by && <p className="text-xs text-muted-foreground">{t('Submitted by')}: {task.submitted_by.nickname || task.submitted_by.email} ({task.submitted_by.email})</p>}</div>{task.task_type === 'group' && <Badge variant="secondary">{(task.child_ids || []).length} {t('child tasks')}</Badge>}<Badge variant={task.status === 'failed' ? 'destructive' : task.status === 'completed' ? 'success' : 'secondary'}>{t(task.status)}</Badge><ChevronDown className={`h-4 w-4 transition-transform ${expanded.has(task.task_id) ? 'rotate-180' : ''}`} /></button>
    <div className="space-y-1"><div className="flex justify-between text-xs"><span>{t('Progress')}</span><span>{task.progress}%</span></div><div className="h-2 overflow-hidden rounded-full bg-muted"><div className="h-full bg-primary transition-all" style={{ width: `${task.progress}%` }} /></div></div>
    {expanded.has(task.task_id) && <>
    {task.error && <p className="rounded-lg bg-destructive/10 p-2 text-xs text-destructive">{task.error}</p>}
    <div className="rounded-xl border p-3"><p className="text-sm font-medium">{t('Prompt')}</p><p className="mt-2 whitespace-pre-wrap text-sm text-muted-foreground">{task.prompt}</p></div>
    {task.task_type !== 'group' && <div className="rounded-xl border p-3"><p className="text-sm font-medium">{t('Model')}: {task.model_display || String(task.settings.model_id || '--')}</p><pre className="mt-3 overflow-x-auto whitespace-pre-wrap text-xs text-muted-foreground">{JSON.stringify(task.settings, null, 2)}</pre></div>}
    {task.references.length > 0 && <div><p className="mb-2 text-sm font-medium">{t('Reference Images')}</p><div className="grid grid-cols-2 gap-3 sm:grid-cols-4">{task.references.map((item, index) => <TaskImage key={index} task={task} kind="reference" index={index} name={item.name} />)}</div></div>}
    {task.outputs.length > 0 && <div><p className="mb-2 text-sm font-medium">{t('Output Images')}</p><div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">{task.outputs.map((item, index) => <TaskImage key={index} task={task} kind="output" index={index} name={item.name} />)}</div></div>}
    {task.task_type === 'group' && <div className="space-y-3"><p className="text-sm font-medium">{t('Child tasks')}</p>{(task.child_ids || []).map((id) => { const child = tasks.find((item) => item.task_id === id); return child ? renderTask(child, true) : null })}</div>}
    </>}
  </article> }
  return <div className="space-y-4">
    <div className="flex flex-wrap items-start justify-between gap-3"><div><h2 className="text-xl font-semibold">{t('Image Generation Tasks')}</h2><p className="text-sm text-muted-foreground">{t('Each account retains its latest image-generation tasks.')}</p></div><Button variant="outline" size="sm" onClick={load}><RefreshCw className="mr-2 h-4 w-4" />{t('Refresh')}</Button></div>
    <div className="grid gap-3 rounded-2xl border bg-card p-4 sm:grid-cols-2 lg:grid-cols-6">
      <Input value={query} onChange={(event) => setQuery(event.target.value)} placeholder={t('Search tasks')} />
      {users.length > 0 && <select className="h-10 rounded-xl border bg-background px-3 text-sm" value={selectedUser} onChange={(event) => setSelectedUser(event.target.value)}><option value="">{t('All users')}</option>{users.map(([id, owner]) => <option key={id} value={id}>{owner.nickname || owner.email}</option>)}</select>}
      <select className="h-10 rounded-xl border bg-background px-3 text-sm" value={selectedProvider} onChange={(event) => setSelectedProvider(event.target.value)}><option value="">{t('All providers')}</option>{providers.map(([id, name]) => <option key={id} value={id}>{name}</option>)}</select>
      <select className="h-10 rounded-xl border bg-background px-3 text-sm" value={selectedModel} onChange={(event) => setSelectedModel(event.target.value)}><option value="">{t('All models')}</option>{models.map((model) => <option key={model} value={model}>{model}</option>)}</select>
      <label className="space-y-1 text-xs text-muted-foreground"><span>{t('From date')}</span><Input type="date" value={fromDate} onChange={(event) => setFromDate(event.target.value)} /></label>
      <label className="space-y-1 text-xs text-muted-foreground"><span>{t('To date')}</span><Input type="date" value={toDate} onChange={(event) => setToDate(event.target.value)} /></label>
    </div>
    {loadError && <div className="rounded-xl border border-destructive/30 bg-destructive/10 p-3 text-sm text-destructive">{loadError}</div>}
    {filteredTasks.length === 0 ? <div className="rounded-2xl border border-dashed p-10 text-center text-muted-foreground">{tasks.length ? t('No matching tasks.') : t('No image-generation tasks yet.')}</div> : filteredTasks.map((task) => renderTask(task))}
  </div>
}
