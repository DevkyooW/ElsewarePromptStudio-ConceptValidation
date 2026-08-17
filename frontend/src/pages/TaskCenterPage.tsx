import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import {
  Bot,
  CheckCircle2,
  ChevronRight,
  CircleAlert,
  Clapperboard,
  ExternalLink,
  FileText,
  ListTree,
  Loader2,
  OctagonX,
  Search,
  Send,
  Terminal,
  Trash2,
} from 'lucide-react'
import { useAgentCenter } from '@/components/agents/AgentCenter'
import { cancelGlobalAgentRun, deleteGlobalAgentRun, getGlobalAgentRun, type GlobalAgentRun } from '@/api/agentRuns'
import { applyAgentRun, getWorkspace, sendAgentMessage, type ProjectCapability } from '@/api/projects'
import { useAuthStore } from '@/stores/authStore'
import { useLanguage } from '@/i18n/LanguageProvider'
import { Button } from '@/components/ui/Button'
import { Badge } from '@/components/ui/Badge'
import { cn } from '@/lib/utils'
import { ImageTasksPanel } from '@/components/imagegen/ImageTasksPanel'

type StatusFilter = 'all' | GlobalAgentRun['status']

const STATUS_FILTERS: StatusFilter[] = ['all', 'running', 'completed', 'failed', 'cancelled']

function statusIcon(status: GlobalAgentRun['status'], className = 'h-4 w-4') {
  if (status === 'running') return <Loader2 className={cn(className, 'animate-spin text-primary')} />
  if (status === 'completed') return <CheckCircle2 className={cn(className, 'text-[hsl(var(--success))]')} />
  return <CircleAlert className={cn(className, 'text-destructive')} />
}

function runTypeLabel(run: GlobalAgentRun): string {
  switch (run.run_type) {
    case 'shot_design':
      return 'Shot design'
    case 'prompt_generation':
      return 'Prompt generation'
    case 'manual_scene_refinement':
      return 'Manual refinement'
    case 'vfx_import':
      return 'VFX import'
    default:
      return 'Scene analysis'
  }
}

function AgentTaskCenterPage() {
  const { runs, runningCount } = useAgentCenter()
  const { user } = useAuthStore()
  const { t } = useLanguage()
  const [filter, setFilter] = useState<StatusFilter>('all')
  const [query, setQuery] = useState('')
  const [creatorFilter, setCreatorFilter] = useState('all')
  const [expanded, setExpanded] = useState<Set<string>>(() => new Set())
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [detail, setDetail] = useState<GlobalAgentRun | null>(null)
  const [tab, setTab] = useState<'plan' | 'output'>('plan')
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState<{ kind: 'ok' | 'error'; text: string } | null>(null)
  const [capabilities, setCapabilities] = useState<Record<string, ProjectCapability[]>>({})
  const [message, setMessage] = useState('')

  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase()
    return runs.filter((run) => {
      if (filter !== 'all' && run.status !== filter) return false
      if (creatorFilter !== 'all' && run.creator?.user_id !== creatorFilter) return false
      if (!needle) return true
      return [run.project_name, run.skill_id, run.run_type || '', run.run_id, run.model, run.creator?.nickname, run.creator?.username, run.creator?.email]
        .join(' ')
        .toLowerCase()
        .includes(needle)
    })
  }, [runs, filter, query, creatorFilter])

  const creators = useMemo(() => Array.from(new Map(runs.flatMap((run) => run.creator ? [[run.creator.user_id, run.creator] as const] : [])).values()), [runs])

  const counts = useMemo(() => {
    const base: Record<StatusFilter, number> = { all: runs.length, running: 0, completed: 0, failed: 0, cancelled: 0 }
    for (const run of runs) base[run.status] += 1
    return base
  }, [runs])

  const selectRun = useCallback(async (run: GlobalAgentRun, nextTab: 'plan' | 'output' = 'plan') => {
    setSelectedId(run.run_id)
    setTab(nextTab)
    setNotice(null)
    try {
      setDetail(await getGlobalAgentRun(run.project_id, run.run_id))
    } catch {
      setDetail(run)
    }
  }, [])

  const toggleExpand = useCallback((run: GlobalAgentRun) => {
    setExpanded((current) => {
      const next = new Set(current)
      if (next.has(run.run_id)) next.delete(run.run_id)
      else next.add(run.run_id)
      return next
    })
  }, [])

  // Keep the detail panel fresh while the selected task is running.
  useEffect(() => {
    if (!detail || detail.run_id !== selectedId || detail.status !== 'running') return
    let active = true
    const timer = window.setInterval(async () => {
      try {
        const fresh = await getGlobalAgentRun(detail.project_id, detail.run_id)
        if (active) setDetail(fresh)
      } catch {
        // Keep the last known state on transient failures.
      }
    }, 4000)
    return () => {
      active = false
      window.clearInterval(timer)
    }
  }, [detail?.project_id, detail?.run_id, detail?.status, selectedId])

  // Load project capabilities lazily so Apply can be gated like in the workspace.
  useEffect(() => {
    if (!detail || detail.status !== 'completed' || detail.applied_at) return
    if (capabilities[detail.project_id]) return
    let active = true
    getWorkspace(detail.project_id)
      .then((response) => {
        if (active) setCapabilities((current) => ({ ...current, [detail.project_id]: response.capabilities }))
      })
      .catch(() => undefined)
    return () => {
      active = false
    }
  }, [detail?.project_id, detail?.run_id, detail?.status, detail?.applied_at, capabilities])

  const caps = detail ? capabilities[detail.project_id] || [] : []
  const canApply =
    !!detail &&
    detail.status === 'completed' &&
    !detail.applied_at &&
    !!detail.result &&
    (user?.role === 'admin' ||
      (detail.run_type === 'prompt_generation' ? caps.includes('prompts:write') : caps.includes('script:write')))

  async function terminate() {
    if (!detail) return
    setBusy(true)
    try {
      setDetail(await cancelGlobalAgentRun(detail.project_id, detail.run_id))
      setNotice({ kind: 'ok', text: t('Task terminated') })
    } catch {
      setNotice({ kind: 'error', text: t('Unable to terminate task') })
    } finally {
      setBusy(false)
    }
  }

  async function remove() {
    if (!detail) return
    if (!window.confirm(t('Delete this Agent conversation?'))) return
    setBusy(true)
    try {
      await deleteGlobalAgentRun(detail.project_id, detail.run_id)
      setDetail(null)
      setSelectedId(null)
    } catch {
      setNotice({ kind: 'error', text: t('Unable to delete task') })
    } finally {
      setBusy(false)
    }
  }

  async function apply() {
    if (!detail) return
    setBusy(true)
    try {
      try {
        await applyAgentRun(detail.project_id, detail.run_id)
      } catch (error: any) {
        const responseDetail = error.response?.data?.detail
        if (responseDetail?.code !== 'breakdown_confirmation_required') throw error
        const diagnostics = responseDetail.diagnostics || {}
        if (!window.confirm(t('The semantic breakdown requires substantial repairs or differs greatly from rule detection ({scenes} scenes, {coverage}% source coverage). Continue?', { scenes: diagnostics.scene_count || 0, coverage: Math.round(Number(diagnostics.source_coverage || 0) * 100) }))) return
        await applyAgentRun(detail.project_id, detail.run_id, true)
      }
      setDetail({ ...detail, applied_at: new Date().toISOString() })
      setNotice({ kind: 'ok', text: t('Draft applied to project') })
    } catch (error) {
      const detailText = (error as { response?: { data?: { detail?: string } } })?.response?.data?.detail
      setNotice({ kind: 'error', text: detailText || t('Unable to apply Agent draft') })
    } finally {
      setBusy(false)
    }
  }

  async function sendFollowUp() {
    if (!detail || !message.trim()) return
    setBusy(true)
    try {
      const updated = await sendAgentMessage(detail.project_id, detail.run_id, message)
      setDetail({ ...detail, ...updated })
      setMessage('')
      setTab('output')
    } catch {
      setNotice({ kind: 'error', text: t('Unable to send Agent message') })
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="flex items-center gap-2 text-2xl font-semibold tracking-tight">
            <ListTree className="h-5 w-5 text-primary" />
            {t('Task center')}
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            {t('Submit, monitor, and terminate Agent tasks; review each returned plan.')}
          </p>
        </div>
        {runningCount > 0 && (
          <Badge variant="secondary" className="gap-1.5">
            <Loader2 className="h-3 w-3 animate-spin" />
            {t('{count} running', { count: runningCount })}
          </Badge>
        )}
      </header>

      <div className="flex flex-wrap items-center gap-2">
        {STATUS_FILTERS.map((status) => (
          <button
            key={status}
            onClick={() => setFilter(status)}
            className={cn(
              'rounded-full border px-3 py-1.5 text-xs font-medium transition-colors',
              filter === status
                ? 'border-primary bg-primary text-primary-foreground'
                : 'border-border bg-card/60 text-muted-foreground hover:bg-accent',
            )}
          >
            {t(status === 'all' ? 'All' : status)} · {counts[status]}
          </button>
        ))}
        {user?.role === 'admin' && <select value={creatorFilter} onChange={(event) => setCreatorFilter(event.target.value)} className="h-9 rounded-full border bg-card/60 px-3 text-xs outline-none focus:border-primary"><option value="all">{t('All users')}</option>{creators.map((creator) => <option key={creator.user_id} value={creator.user_id}>{creator.nickname || creator.username || creator.email}</option>)}</select>}
        <label className="relative ml-auto flex items-center">
          <Search className="pointer-events-none absolute left-2.5 h-3.5 w-3.5 text-muted-foreground" />
          <input
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder={t('Search tasks')}
            className="h-9 w-full rounded-full border bg-card/60 pl-8 pr-3 text-xs outline-none transition-colors focus:border-primary sm:w-56"
          />
        </label>
      </div>

      <div className="grid min-h-[560px] gap-4 lg:grid-cols-[400px_1fr]">
        <section className="max-h-[78vh] overflow-auto rounded-2xl border border-border/60 bg-card/40 p-2">
          {filtered.length === 0 ? (
            <div className="grid h-64 place-items-center p-6 text-center">
              <div>
                <Bot className="mx-auto mb-3 h-8 w-8 text-muted-foreground" />
                <p className="text-sm text-muted-foreground">{t('No Agent tasks yet.')}</p>
                <p className="mt-1 text-xs text-muted-foreground">
                  {t('Start a task from a project workspace: analysis, shot design, or Batch prompts.')}
                </p>
              </div>
            </div>
          ) : (
            filtered.map((run) => (
              <TaskRow
                key={run.run_id}
                run={run}
                admin={user?.role === 'admin'}
                active={selectedId === run.run_id}
                expanded={expanded.has(run.run_id)}
                onSelect={() => selectRun(run)}
                onToggle={() => toggleExpand(run)}
                onOpenOutput={() => selectRun(run, 'output')}
              />
            ))
          )}
        </section>

        <section className="flex min-h-[560px] flex-col overflow-hidden rounded-2xl border border-border/60 bg-card/40">
          {!detail ? (
            <div className="grid flex-1 place-items-center p-8 text-center">
              <div>
                <Terminal className="mx-auto mb-3 h-8 w-8 text-muted-foreground" />
                <p className="text-sm text-muted-foreground">{t('Select a task to review its plan and output.')}</p>
              </div>
            </div>
          ) : (
            <>
              <header className="flex flex-wrap items-start justify-between gap-3 border-b border-border/60 px-5 py-4">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    {statusIcon(detail.status)}
                    <span className="truncate font-medium">{detail.project_name}</span>
                    <Badge variant="secondary">{t(detail.status)}</Badge>
                    <Badge variant="outline">{t(runTypeLabel(detail))}</Badge>
                    {detail.applied_at && <Badge variant="secondary">{t('Applied')}</Badge>}
                  </div>
                  <p className="mt-1 text-xs text-muted-foreground">
                    {t(runTypeLabel(detail))} · {detail.skill_id} · {detail.engine} · {detail.model}
                  </p>
                  <div className="mt-2 flex items-center gap-2"><div className="h-1.5 w-48 max-w-full overflow-hidden rounded-full bg-muted"><div className="h-full rounded-full bg-primary transition-all" style={{ width: `${Math.max(0, Math.min(100, detail.progress ?? (detail.status === 'running' ? 10 : 100)))}%` }} /></div><span className="text-xs text-muted-foreground">{detail.progress ?? (detail.status === 'running' ? 10 : 100)}%</span></div>
                </div>
                <div className="flex flex-wrap gap-2">
                  {detail.status === 'running' && (
                    <Button variant="outline" size="sm" onClick={terminate} disabled={busy}>
                      <OctagonX className="h-3.5 w-3.5" />
                      {t('Terminate')}
                    </Button>
                  )}
                  {canApply && (
                    <Button size="sm" onClick={apply} disabled={busy}>
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      {t('Apply to project')}
                    </Button>
                  )}
                  <Link to={`/projects/${detail.project_id}`}>
                    <Button variant="outline" size="sm">
                      <ExternalLink className="h-3.5 w-3.5" />
                      {t('Open project')}
                    </Button>
                  </Link>
                  <Button variant="outline" size="sm" onClick={remove} disabled={busy}>
                    <Trash2 className="h-3.5 w-3.5" />
                    {t('Delete')}
                  </Button>
                </div>
              </header>

              <div className="flex items-center gap-1 border-b border-border/60 px-5 py-2">
                {(
                  [
                    ['plan', t('Plan'), FileText],
                    ['output', t('Output'), Terminal],
                  ] as const
                ).map(([key, label, Icon]) => (
                  <button
                    key={key}
                    onClick={() => setTab(key)}
                    className={cn(
                      'flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition-colors',
                      tab === key ? 'bg-primary text-primary-foreground' : 'text-muted-foreground hover:bg-accent',
                    )}
                  >
                    <Icon className="h-3.5 w-3.5" />
                    {label}
                  </button>
                ))}
              </div>

              <div className="min-h-0 flex-1 overflow-auto">
                {tab === 'plan' ? (
                  <PlanView run={detail} />
                ) : (
                  <div className="flex h-full min-h-[320px] flex-col">
                    <pre className="min-h-0 flex-1 overflow-auto whitespace-pre-wrap bg-zinc-950 p-5 font-mono text-xs leading-5 text-zinc-100">
                      {detail.output?.map((item) => item.content).join('') || t('Waiting for Agent output...')}
                    </pre>
                    {detail.run_type === 'manual_scene_refinement' && (
                      <div className="flex gap-2 border-t border-border/60 p-3">
                        <textarea
                          className="min-h-12 flex-1 rounded-xl border bg-background px-3 py-2 text-sm"
                          value={message}
                          onChange={(event) => setMessage(event.target.value)}
                          placeholder={t('Continue refining this scene...')}
                          disabled={detail.status === 'running'}
                        />
                        <Button onClick={sendFollowUp} disabled={busy || detail.status === 'running' || !message.trim()}>
                          <Send className="h-3.5 w-3.5" />
                          {t('Send')}
                        </Button>
                      </div>
                    )}
                  </div>
                )}
              </div>

              <footer className="flex flex-wrap items-center justify-between gap-2 border-t border-border/60 px-5 py-2 text-xs text-muted-foreground">
                <span>
                  {new Date(detail.created_at).toLocaleString()}
                  {detail.finished_at ? ` — ${new Date(detail.finished_at).toLocaleString()}` : ''}
                </span>
                <span>{detail.run_id}</span>
              </footer>
            </>
          )}
        </section>
      </div>

      {notice && (
        <div
          className={cn(
            'fixed bottom-6 left-1/2 z-[70] -translate-x-1/2 rounded-xl border px-4 py-2.5 text-sm shadow-xl',
            notice.kind === 'error' ? 'border-red-500/40 bg-red-500/10 text-red-600 dark:text-red-400' : 'border-emerald-500/40 bg-emerald-500/10 text-emerald-700 dark:text-emerald-400',
          )}
        >
          {notice.text}
        </div>
      )}
    </div>
  )
}

export function TaskCenterPage() {
  const { t } = useLanguage()
  const [params, setParams] = useSearchParams()
  const requestedTab = params.get('tab') || sessionStorage.getItem('task-center-tab')
  const taskType = requestedTab === 'image' ? 'image' : 'agent'
  const selectTab = (tab: 'agent' | 'image') => { sessionStorage.setItem('task-center-tab', tab); setParams({ tab }) }
  return <div className="space-y-5"><div className="flex gap-1 overflow-x-auto rounded-2xl border bg-muted/30 p-1"><button onClick={() => selectTab('agent')} className={cn('rounded-xl px-4 py-2 text-sm font-medium', taskType === 'agent' ? 'bg-background shadow-sm' : 'text-muted-foreground')}>{t('Agent Tasks')}</button><button onClick={() => selectTab('image')} className={cn('rounded-xl px-4 py-2 text-sm font-medium', taskType === 'image' ? 'bg-background shadow-sm' : 'text-muted-foreground')}>{t('Image Generation Tasks')}</button></div>{taskType === 'agent' ? <AgentTaskCenterPage /> : <ImageTasksPanel />}</div>
}

function TaskRow({
  run,
  admin,
  active,
  expanded,
  onSelect,
  onToggle,
  onOpenOutput,
}: {
  run: GlobalAgentRun
  admin: boolean
  active: boolean
  expanded: boolean
  onSelect: () => void
  onToggle: () => void
  onOpenOutput: () => void
}) {
  const { t } = useLanguage()
  const creator = run.creator?.nickname || run.creator?.username || run.creator?.email
  const items = planItems(run, t)
  return (
    <div
      className={cn(
        'mb-1 rounded-xl border transition-colors',
        active ? 'border-primary/50 bg-primary/10' : 'border-transparent hover:border-border hover:bg-muted/50',
      )}
    >
      <button onClick={onSelect} className="w-full px-3 py-3 text-left">
        <div className="flex items-center justify-between gap-2">
          <span className="flex min-w-0 items-center gap-2 text-sm font-medium">
            {statusIcon(run.status)}
            <span className="truncate">{run.project_name}</span>
          </span>
          <span className="shrink-0 text-[10px] text-muted-foreground">{new Date(run.created_at).toLocaleString()}</span>
        </div>
        <div className="mt-1 flex items-center gap-2">
          <p className="min-w-0 flex-1 truncate text-xs text-muted-foreground">
            {t(runTypeLabel(run))} · {run.engine} · {run.model}
          </p>
          <span
            role="button"
            aria-label={t('Toggle plan items')}
            onClick={(event) => {
              event.stopPropagation()
              onToggle()
            }}
            className={cn('grid h-5 w-5 shrink-0 place-items-center rounded text-muted-foreground hover:bg-accent', expanded && 'rotate-90')}
          >
            <ChevronRight className="h-3.5 w-3.5" />
          </span>
        </div>
        {admin && creator && <p className="mt-1 truncate text-xs text-primary">{t('Created by')}: {creator}</p>}
        <div className="mt-2 flex items-center gap-2"><div className="h-1 flex-1 overflow-hidden rounded-full bg-muted"><div className="h-full rounded-full bg-primary" style={{ width: `${Math.max(0, Math.min(100, run.progress ?? (run.status === 'running' ? 10 : 100)))}%` }} /></div><span className="text-[10px] text-muted-foreground">{run.progress ?? (run.status === 'running' ? 10 : 100)}%</span></div>
        {run.error && <p className="mt-1 truncate text-xs text-destructive">{run.error}</p>}
      </button>
      {expanded && (
        <div className="border-t border-border/50 px-3 py-2">
          {items.length === 0 ? (
            <p className="py-1 text-xs text-muted-foreground">
              {run.status === 'running' ? t('The plan appears here when the task completes.') : t('No plan was produced.')}
            </p>
          ) : (
            <ul className="space-y-0.5">
              {items.map((item) => (
                <li key={item.key}>
                  <button
                    onClick={item.kind === 'output' ? onOpenOutput : onSelect}
                    className="flex w-full items-center gap-2 rounded-lg px-2 py-1.5 text-left text-xs text-muted-foreground transition-colors hover:bg-accent hover:text-accent-foreground"
                  >
                    <item.icon className="h-3.5 w-3.5 shrink-0" />
                    <span className="truncate">{item.label}</span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  )
}

function planItems(
  run: GlobalAgentRun,
  t: (text: string, vars?: Record<string, string | number>) => string,
): Array<{ key: string; label: string; kind: 'plan' | 'output'; icon: typeof FileText }> {
  const plan = run.plan
  if (!plan) {
    if (run.error) return [{ key: 'output', label: run.error, kind: 'output', icon: CircleAlert }]
    return []
  }
  const items: Array<{ key: string; label: string; kind: 'plan' | 'output'; icon: typeof FileText }> = []
  if (plan.run_type === 'shot_design') {
    items.push({ key: 'scenes', label: t('{count} scenes', { count: plan.scenes ?? 0 }), kind: 'plan', icon: Clapperboard })
    items.push({ key: 'shots', label: t('{count} shots', { count: plan.shots ?? 0 }), kind: 'plan', icon: FileText })
    items.push({ key: 'batches', label: t('{count} batches', { count: plan.batches ?? 0 }), kind: 'plan', icon: ListTree })
  } else if (plan.run_type === 'prompt_generation') {
    items.push({ key: 'prompts', label: t('{count} Batch prompts', { count: plan.batch_prompts ?? 0 }), kind: 'plan', icon: FileText })
    items.push({ key: 'duration', label: t('{seconds}s estimated', { seconds: Math.round(plan.estimated_seconds ?? 0) }), kind: 'plan', icon: Terminal })
  } else {
    items.push({ key: 'scenes', label: t('{count} scenes', { count: plan.scenes ?? 0 }), kind: 'plan', icon: Clapperboard })
    items.push({ key: 'knowledge', label: t('{count} knowledge entries', { count: plan.knowledge ?? 0 }), kind: 'plan', icon: FileText })
    if (plan.entity_mapping_proposals) {
      items.push({ key: 'mappings', label: t('{count} term mappings', { count: plan.entity_mapping_proposals }), kind: 'plan', icon: ListTree })
    }
  }
  if (plan.run_type === 'vfx_import') {
    items.push({ key: 'entries', label: t('{count} reference entries', { count: plan.entries ?? 0 }), kind: 'plan', icon: FileText })
  }
  items.push({ key: 'output', label: t('Agent output'), kind: 'output', icon: Terminal })
  return items
}

function PlanView({ run }: { run: GlobalAgentRun }) {
  const { t } = useLanguage()
  const result = run.result
  if (run.status === 'running') {
    return (
      <div className="grid h-64 place-items-center text-center">
        <div>
          <Loader2 className="mx-auto mb-3 h-7 w-7 animate-spin text-primary" />
          <p className="text-sm text-muted-foreground">{t('The plan appears here when the task completes.')}</p>
        </div>
      </div>
    )
  }
  if (!result) {
    return (
      <div className="grid h-64 place-items-center text-center">
        <p className="text-sm text-muted-foreground">{run.error || t('No plan was produced.')}</p>
      </div>
    )
  }

  if (run.run_type === 'vfx_import' && result.entries) {
    return (
      <div className="space-y-3 p-5">
        {result.entries.map((entry) => (
          <article key={entry.file} className="rounded-xl border border-border/60 bg-background/60 px-3 py-2.5">
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <Badge variant="outline">{entry.category}</Badge>
              <span className="font-medium">{entry.name}</span>
              {entry.fx_family && <span className="text-primary">{entry.fx_family}</span>}
            </div>
            <p className="mt-1 break-all text-xs text-muted-foreground">{entry.file}</p>
            <p className="mt-1 text-xs text-muted-foreground">{entry.description}</p>
          </article>
        ))}
      </div>
    )
  }

  if (run.run_type === 'shot_design' && result.shots) {
    const byScene = new Map<number, NonNullable<typeof result.shots>>()
    for (const shot of result.shots) {
      const list = byScene.get(shot.source_scene_number) || []
      list.push(shot)
      byScene.set(shot.source_scene_number, list)
    }
    return (
      <div className="space-y-5 p-5">
        {[...byScene.entries()]
          .sort(([a], [b]) => a - b)
          .map(([sceneNumber, shots]) => (
            <section key={sceneNumber}>
              <h3 className="mb-2 flex items-center gap-2 text-sm font-semibold">
                <Clapperboard className="h-4 w-4 text-primary" />
                {t('Scene {number}', { number: sceneNumber })}
                <span className="text-xs font-normal text-muted-foreground">{t('{count} shots', { count: shots.length })}</span>
              </h3>
              <ul className="space-y-1.5">
                {shots.map((shot) => (
                  <li key={`${sceneNumber}-${shot.order}`} className="rounded-xl border border-border/60 bg-background/60 px-3 py-2">
                    <div className="flex flex-wrap items-center gap-2 text-xs">
                      <Badge variant="outline">#{shot.order}</Badge>
                      <span className="font-medium">{shot.task}</span>
                      <span className="text-muted-foreground">{shot.shot_size}</span>
                      <span className="text-muted-foreground">{shot.camera_position} · {shot.camera_movement}</span>
                      <span className="ml-auto text-muted-foreground">{shot.duration_seconds}s</span>
                    </div>
                    <p className="mt-1 text-xs text-muted-foreground">{shot.description}</p>
                    {shot.vfx_markers.length > 0 && (
                      <p className="mt-1 text-xs text-primary">{shot.vfx_markers.join(' ')}</p>
                    )}
                  </li>
                ))}
              </ul>
            </section>
          ))}
        {result.batches && result.batches.length > 0 && (
          <section>
            <h3 className="mb-2 text-sm font-semibold">{t('{count} batches', { count: result.batches.length })}</h3>
            <div className="flex flex-wrap gap-2">
              {result.batches.map((batch) => (
                <Badge key={`${batch.source_scene_number}-${batch.batch_index}`} variant="secondary">
                  {t('Scene {number}', { number: batch.source_scene_number })} · Batch {batch.batch_index} ·{' '}
                  {batch.shot_orders.join('+')} · {batch.estimated_seconds}s
                </Badge>
              ))}
            </div>
          </section>
        )}
      </div>
    )
  }

  if (run.run_type === 'prompt_generation' && result.batch_prompts) {
    return (
      <div className="space-y-3 p-5">
        {result.batch_prompts.map((batch) => (
          <article key={`${batch.source_scene_number}-${batch.batch_index}`} className="rounded-xl border border-border/60 bg-background/60">
            <header className="flex flex-wrap items-center gap-2 border-b border-border/50 px-3 py-2 text-xs">
              <Badge variant="outline">Batch {batch.batch_index}</Badge>
              <span className="text-muted-foreground">{t('Scene {number}', { number: batch.source_scene_number })}</span>
              <span className="text-muted-foreground">{t('{count} shots', { count: batch.metadata.shot_count })}</span>
              <span className="text-muted-foreground">{batch.estimated_seconds}s</span>
              <span className="ml-auto text-muted-foreground">{batch.metadata.characters}</span>
            </header>
            <pre className="max-h-48 overflow-auto whitespace-pre-wrap px-3 py-2 font-mono text-xs leading-5">{batch.content}</pre>
          </article>
        ))}
      </div>
    )
  }

  if (result.scenes) {
    return (
      <div className="space-y-3 p-5">
        {result.scenes.map((scene) => (
          <article key={scene.source_scene_number} className="rounded-xl border border-border/60 bg-background/60 px-3 py-2.5">
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <Badge variant="outline">#{scene.source_scene_number}</Badge>
              <span className="font-medium">{scene.resolved_scene_title || scene.title}</span>
            </div>
            <p className="mt-1 text-xs text-muted-foreground">{scene.summary}</p>
            {(scene.characters.length > 0 || scene.props.length > 0) && (
              <p className="mt-1 text-xs text-muted-foreground">
                {scene.characters.join(' · ')}
                {scene.props.length > 0 ? ` — ${scene.props.join(' · ')}` : ''}
              </p>
            )}
          </article>
        ))}
        {result.knowledge && result.knowledge.length > 0 && (
          <p className="text-xs text-muted-foreground">
            {t('{count} knowledge entries', { count: result.knowledge.length })}
          </p>
        )}
      </div>
    )
  }

  return <pre className="overflow-auto whitespace-pre-wrap p-5 font-mono text-xs leading-5">{JSON.stringify(result, null, 2)}</pre>
}
