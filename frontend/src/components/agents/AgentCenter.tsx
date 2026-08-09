import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Bell, Bot, CheckCircle2, CircleAlert, Clock3, ExternalLink, Loader2, OctagonX, Terminal, Trash2, X } from 'lucide-react'
import { cancelGlobalAgentRun, deleteGlobalAgentRun, getGlobalAgentRun, listGlobalAgentRuns, type GlobalAgentRun } from '@/api/agentRuns'
import { sendAgentMessage } from '@/api/projects'
import { listImageTasks, type ImageTask } from '@/api/imageTasks'
import { useAuthStore } from '@/stores/authStore'
import { useLanguage } from '@/i18n/LanguageProvider'
import { Button } from '@/components/ui/Button'
import { Badge } from '@/components/ui/Badge'

interface AgentCenterContextValue {
  runs: GlobalAgentRun[]
  runningCount: number
  notificationCount: number
  openCenter: (run?: GlobalAgentRun) => void
  openNotifications: () => void
}

const AgentCenterContext = createContext<AgentCenterContextValue | null>(null)

export function useAgentCenter() {
  const value = useContext(AgentCenterContext)
  if (!value) throw new Error('useAgentCenter must be used inside AgentCenterProvider')
  return value
}

function statusIcon(status: GlobalAgentRun['status'] | ImageTask['status']) {
  if (status === 'running' || status === 'queued') return <Loader2 className="h-4 w-4 animate-spin text-primary" />
  if (status === 'completed') return <CheckCircle2 className="h-4 w-4 text-[hsl(var(--success))]" />
  return <CircleAlert className="h-4 w-4 text-destructive" />
}

export function AgentCenterProvider({ children }: { children: ReactNode }) {
  const { user } = useAuthStore()
  const { t } = useLanguage()
  const navigate = useNavigate()
  const [runs, setRuns] = useState<GlobalAgentRun[]>([])
  const [imageTasks, setImageTasks] = useState<ImageTask[]>([])
  const [centerOpen, setCenterOpen] = useState(false)
  const [notificationsOpen, setNotificationsOpen] = useState(false)
  const [selected, setSelected] = useState<GlobalAgentRun | null>(null)
  const [toast, setToast] = useState<{ id: string; kind: 'agent' | 'image'; text: string; status: GlobalAgentRun['status'] | ImageTask['status'] } | null>(null)
  const [lastSeenAt, setLastSeenAt] = useState(0)
  const snapshotRef = useRef<Map<string, GlobalAgentRun['status']>>(new Map())
  const imageSnapshotRef = useRef<Map<string, ImageTask['status']>>(new Map())
  const initializedRef = useRef(false)

  const seenKey = user ? `elseware-agent-notifications-seen:${user.user_id}` : ''

  const refresh = useCallback(async () => {
    if (!user) return
    const [next, nextImages] = await Promise.all([listGlobalAgentRuns(), listImageTasks()])
    if (initializedRef.current) {
      const previous = snapshotRef.current
      const changed = next.find((run) => previous.get(run.run_id) && previous.get(run.run_id) !== run.status)
        || next.find((run) => !previous.has(run.run_id) && run.status === 'running')
      if (changed) {
        setToast({
          id: `${changed.run_id}:${changed.status}`,
          kind: 'agent',
          status: changed.status,
          text: changed.status === 'running'
            ? t('Agent task started: {project}', { project: changed.project_name })
            : changed.status === 'completed'
              ? t('Agent task completed: {project}', { project: changed.project_name })
              : t('Agent task failed: {project}', { project: changed.project_name }),
        })
      }
      const changedImage = nextImages.find((task) => {
        const previous = imageSnapshotRef.current.get(task.task_id)
        return previous && previous !== task.status && ['completed', 'failed'].includes(task.status)
      })
      if (changedImage) setToast({ id: `${changedImage.task_id}:${changedImage.status}`, kind: 'image', status: changedImage.status, text: changedImage.status === 'completed' ? t('Image task completed: {id}', { id: changedImage.task_id }) : t('Image task failed: {id}', { id: changedImage.task_id }) })
    }
    snapshotRef.current = new Map(next.map((run) => [run.run_id, run.status]))
    imageSnapshotRef.current = new Map(nextImages.map((task) => [task.task_id, task.status]))
    initializedRef.current = true
    setRuns(next)
    setImageTasks(nextImages)
    if (selected?.status === 'running') {
      const summary = next.find((run) => run.run_id === selected.run_id)
      if (summary) {
        try { setSelected(await getGlobalAgentRun(summary.project_id, summary.run_id)) } catch { /* Keep last output. */ }
      }
    }
  }, [selected?.run_id, selected?.status, t, user?.user_id])

  useEffect(() => {
    if (!user) {
      setRuns([])
      setImageTasks([])
      setSelected(null)
      initializedRef.current = false
      return
    }
    const storedSeenAt = localStorage.getItem(seenKey)
    const initialSeenAt = storedSeenAt ? Number(storedSeenAt) : Date.now()
    if (!storedSeenAt) localStorage.setItem(seenKey, String(initialSeenAt))
    setLastSeenAt(initialSeenAt)
    let active = true
    const poll = async () => {
      try { if (active) await refresh() } catch { /* Preserve last known task state. */ }
    }
    poll()
    const timer = window.setInterval(poll, 5_000)
    return () => { active = false; window.clearInterval(timer) }
  }, [refresh, seenKey, user?.user_id])

  useEffect(() => {
    if (!toast) return
    const timer = window.setTimeout(() => setToast(null), 6_000)
    return () => window.clearTimeout(timer)
  }, [toast?.id])

  const selectRun = useCallback(async (run: GlobalAgentRun) => {
    setCenterOpen(true)
    setNotificationsOpen(false)
    setSelected(run)
    try { setSelected(await getGlobalAgentRun(run.project_id, run.run_id)) } catch { /* Summary remains useful. */ }
  }, [])

  const openCenter = useCallback((run?: GlobalAgentRun) => {
    setCenterOpen(true)
    setNotificationsOpen(false)
    if (run) selectRun(run)
  }, [selectRun])

  const openNotifications = useCallback(() => {
    const now = Date.now()
    localStorage.setItem(seenKey, String(now))
    setLastSeenAt(now)
    setNotificationsOpen(true)
    setCenterOpen(false)
  }, [seenKey])

  const cancelRun = useCallback(async (run: GlobalAgentRun) => {
    setSelected(await cancelGlobalAgentRun(run.project_id, run.run_id))
    await refresh()
  }, [refresh])

  const deleteRun = useCallback(async (run: GlobalAgentRun) => {
    if (!window.confirm(t('Delete this Agent conversation?'))) return
    await deleteGlobalAgentRun(run.project_id, run.run_id)
    setSelected(null)
    await refresh()
  }, [refresh, t])

  const sendMessage = useCallback(async (run: GlobalAgentRun, prompt: string) => {
    setSelected({ ...run, ...(await sendAgentMessage(run.project_id, run.run_id, prompt)) })
    await refresh()
  }, [refresh])

  const runningCount = runs.filter((run) => run.status === 'running').length
  const unreadFinished = runs.filter((run) => run.status !== 'running' && Date.parse(run.finished_at || run.created_at) > lastSeenAt).length
  const notificationCount = runningCount + unreadFinished + imageTasks.filter((task) => ['queued', 'running'].includes(task.status) || (['completed', 'failed'].includes(task.status) && Date.parse(task.updated_at) > lastSeenAt)).length
  const contextValue = useMemo(() => ({ runs, runningCount, notificationCount, openCenter, openNotifications }), [runs, runningCount, notificationCount, openCenter, openNotifications])

  return <AgentCenterContext.Provider value={contextValue}>
    {children}

    <button onClick={() => openCenter()} aria-label={t('Open Agent task center')} title={t('Open Agent task center')} className="btn-press fixed bottom-6 right-6 z-40 grid h-14 w-14 place-items-center rounded-full bg-primary text-primary-foreground shadow-xl shadow-primary/25 transition-transform hover:scale-105">
      <Bot className="h-6 w-6" />
      {runningCount > 0 && <span className="absolute -right-1 -top-1 grid min-h-6 min-w-6 place-items-center rounded-full border-2 border-background bg-destructive px-1 text-[10px] font-bold text-destructive-foreground">{runningCount}</span>}
    </button>

    {toast && <button onClick={() => { if (toast.kind === 'image') { setToast(null); navigate('/tasks?tab=image') } else { const run = runs.find((item) => item.run_id === toast.id.split(':')[0]); if (run) selectRun(run) } }} className="fixed right-5 top-20 z-[70] flex max-w-sm items-start gap-3 rounded-2xl border bg-card p-4 text-left shadow-2xl">
      {statusIcon(toast.status)}<span className="text-sm font-medium">{toast.text}</span>
    </button>}

    {notificationsOpen && <div className="fixed right-4 top-16 z-[60] w-[min(92vw,420px)] overflow-hidden rounded-2xl border bg-card shadow-2xl">
      <div className="flex items-center justify-between border-b px-4 py-3"><div className="flex items-center gap-2"><Bell className="h-4 w-4" /><b>{t('Notifications')}</b></div><Button variant="ghost" size="icon" onClick={() => setNotificationsOpen(false)}><X /></Button></div>
      <div className="max-h-[min(70vh,560px)] overflow-auto p-2">{runs.length === 0 && imageTasks.length === 0 ? <p className="p-6 text-center text-sm text-muted-foreground">{t('No task notifications.')}</p> : <>{imageTasks.slice(0, 8).map((task) => <button key={task.task_id} onClick={() => { setNotificationsOpen(false); navigate('/tasks?tab=image') }} className="mb-1 w-full rounded-xl px-3 py-3 text-left hover:bg-muted/50"><div className="flex items-center gap-2 text-sm font-medium">{statusIcon(task.status)}<span className="truncate">{task.prompt}</span></div><p className="mt-1 break-all font-mono text-[10px] text-primary">{task.task_id}</p></button>)}{runs.slice(0, 8).map((run) => <RunRow key={run.run_id} run={run} admin={Boolean(user?.role === 'admin')} onClick={() => selectRun(run)} compact />)}</>}</div>
      <button className="w-full border-t px-4 py-3 text-sm font-medium text-primary hover:bg-muted/40" onClick={() => { setNotificationsOpen(false); navigate('/tasks') }}>{t('View all tasks')}</button>
    </div>}

    {centerOpen && <div className="fixed inset-0 z-[60] bg-black/40" role="dialog" aria-modal="true"><div className="absolute inset-y-0 right-0 flex w-[min(100vw,1120px)] flex-col bg-background shadow-2xl">
      <div className="flex items-start justify-between gap-2 border-b px-3 py-3 sm:px-5 sm:py-4"><div className="min-w-0"><div className="flex items-center gap-2"><Bot className="h-5 w-5 shrink-0 text-primary" /><h2 className="truncate text-base font-semibold sm:text-lg">{t('Agent task center')}</h2>{runningCount > 0 && <Badge variant="secondary">{t('{count} running', { count: runningCount })}</Badge>}</div><p className="mt-1 hidden text-xs text-muted-foreground sm:block">{user?.role === 'admin' ? t('Administrator view: all server Agent tasks') : t('Only Agent tasks created by you are shown')}</p></div><div className="flex shrink-0 items-center gap-1"><Button className="hidden sm:inline-flex" variant="ghost" size="sm" onClick={() => { setCenterOpen(false); navigate('/tasks') }}>{t('Open task center page')}</Button><Button variant="ghost" size="icon" onClick={() => setCenterOpen(false)}><X /></Button></div></div>
      <div className="grid min-h-0 flex-1 md:grid-cols-[360px_1fr]">
        <div className="max-h-[38vh] overflow-auto border-b p-2 md:max-h-none md:border-b-0 md:border-r">{runs.length === 0 ? <p className="p-8 text-center text-sm text-muted-foreground">{t('No Agent tasks yet.')}</p> : runs.map((run) => <RunRow key={run.run_id} run={run} admin={Boolean(user?.role === 'admin')} active={selected?.run_id === run.run_id} onClick={() => selectRun(run)} />)}</div>
        <AgentConversation run={selected} onCancel={cancelRun} onDelete={deleteRun} onMessage={sendMessage} />
      </div>
    </div></div>}
  </AgentCenterContext.Provider>
}

function RunRow({ run, admin, active, compact, onClick }: { run: GlobalAgentRun; admin: boolean; active?: boolean; compact?: boolean; onClick: () => void }) {
  const { t } = useLanguage()
  const creator = run.creator?.nickname || run.creator?.username || run.creator?.email || t('Unknown user')
  return <button onClick={onClick} className={`mb-1 w-full rounded-xl border px-3 py-3 text-left transition-colors ${active ? 'border-primary/50 bg-primary/10' : 'border-transparent hover:border-border hover:bg-muted/50'}`}>
    <div className="flex items-center justify-between gap-2"><span className="flex min-w-0 items-center gap-2 text-sm font-medium">{statusIcon(run.status)}<span className="truncate">{run.project_name}</span></span><span className="text-[10px] text-muted-foreground">{new Date(run.created_at).toLocaleString()}</span></div>
    <p className="mt-1 truncate text-xs text-muted-foreground">{run.skill_id} · {run.engine} · {run.model}</p>
    {admin && <p className="mt-1 truncate text-xs text-primary">{t('Created by')}: {creator}</p>}
    {!compact && run.error && <p className="mt-1 truncate text-xs text-destructive">{run.error}</p>}
  </button>
}

function AgentConversation({ run, onCancel, onDelete, onMessage }: { run: GlobalAgentRun | null; onCancel: (run: GlobalAgentRun) => Promise<void>; onDelete: (run: GlobalAgentRun) => Promise<void>; onMessage: (run: GlobalAgentRun, prompt: string) => Promise<void> }) {
  const { t } = useLanguage()
  const [message, setMessage] = useState('')
  if (!run) return <div className="grid min-h-0 place-items-center p-8 text-center text-sm text-muted-foreground"><div><Terminal className="mx-auto mb-3 h-8 w-8" /><p>{t('Select an Agent task to view its conversation.')}</p></div></div>
  const output = run.output?.map((item) => item.content).join('') || t('Waiting for Agent output...')
  return <div className="flex min-h-0 flex-col">
    <div className="flex flex-wrap items-center justify-between gap-3 border-b px-5 py-3"><div><div className="flex items-center gap-2 font-medium">{statusIcon(run.status)}{run.project_name}<Badge variant="secondary">{t(run.status)}</Badge></div><p className="mt-1 text-xs text-muted-foreground">{run.model} · {run.provider_id}</p></div><div className="flex gap-2">{run.status === 'running' && <Button variant="outline" size="sm" onClick={() => onCancel(run)}><OctagonX />{t('Terminate')}</Button>}<Button variant="outline" size="sm" onClick={() => onDelete(run)}><Trash2 />{t('Delete')}</Button><Link to={`/projects/${run.project_id}`}><Button variant="outline" size="sm"><ExternalLink className="h-3.5 w-3.5" />{t('Open project')}</Button></Link></div></div>
    <pre className="min-h-0 flex-1 overflow-auto bg-zinc-950 p-5 font-mono text-xs leading-5 text-zinc-100 whitespace-pre-wrap">{output}</pre>
    {run.run_type === 'manual_scene_refinement' && <div className="flex gap-2 border-t p-3"><textarea className="min-h-12 flex-1 rounded-xl border bg-background px-3 py-2 text-sm" value={message} onChange={(event) => setMessage(event.target.value)} placeholder={t('Continue refining this scene...')} disabled={run.status === 'running'} /><Button onClick={async () => { await onMessage(run, message); setMessage('') }} disabled={run.status === 'running' || !message.trim()}>{t('Send')}</Button></div>}
    {run.error && <div className="border-t border-destructive/30 bg-destructive/10 p-4 text-sm text-destructive">{run.error}</div>}
    <div className="flex items-center gap-2 border-t px-5 py-2 text-xs text-muted-foreground"><Clock3 className="h-3.5 w-3.5" />{new Date(run.created_at).toLocaleString()}{run.finished_at ? ` — ${new Date(run.finished_at).toLocaleString()}` : ''}</div>
  </div>
}
