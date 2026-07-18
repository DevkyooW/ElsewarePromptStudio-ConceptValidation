import { FormEvent, useEffect, useMemo, useState, type ReactNode } from 'react'
import { useNavigate } from 'react-router-dom'
import { Badge } from '@/components/ui/Badge'
import { Button } from '@/components/ui/Button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/Card'
import { Input } from '@/components/ui/Input'
import { Textarea } from '@/components/ui/Textarea'
import {
  addProjectMember, createProject, deleteProject, listProjects, removeProjectMember,
  updateProject, updateProjectMember, type Project, type ProjectCapability, type ProjectMember,
} from '@/api/projects'
import { useAppStore } from '@/stores/appStore'
import { useAuthStore } from '@/stores/authStore'
import { CalendarDays, FolderKanban, HardDrive, Pencil, Plus, Trash2, UserPlus, Users, X } from 'lucide-react'
import { useLanguage } from '@/i18n/LanguageProvider'
import { getSection } from '@/api/config'

const CAPABILITIES: Array<[ProjectCapability, string]> = [
  ['script:write', 'Script'], ['knowledge:write', 'Knowledge'], ['assets:write', 'Assets'],
  ['prompts:write', 'Prompts'], ['annotations:write', 'Annotations'], ['agent:run', 'Agents'],
]

type ProjectDraft = {
  name: string
  project_type: string
  description: string
  start_date: string
  target_end_date: string
}

const emptyDraft = (): ProjectDraft => ({ name: '', project_type: 'vertical_drama', description: '', start_date: '', target_end_date: '' })
const DEFAULT_FRONTEND_PROJECT_LIMIT = 10

export function ProjectsPage() {
  const navigate = useNavigate()
  const { t } = useLanguage()
  const { currentProject, setCurrentProject } = useAppStore()
  const user = useAuthStore((state) => state.user)
  const [projects, setProjects] = useState<Project[]>([])
  const [createOpen, setCreateOpen] = useState(false)
  const [editing, setEditing] = useState<Project | null>(null)
  const [memberProject, setMemberProject] = useState<Project | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [projectLimit, setProjectLimit] = useState(DEFAULT_FRONTEND_PROJECT_LIMIT)

  async function load() {
    try {
      const items = await listProjects()
      setProjects(items)
      if (!currentProject && items[0]) setCurrentProject(items[0].project_id)
    } catch (err: any) {
      setError(err.response?.data?.detail || t('Failed to load projects'))
    }
  }

  useEffect(() => {
    load()
    getSection('global').then((global) => {
      const limit = Number(global.frontend_max_projects)
      if (Number.isFinite(limit) && limit >= 1) setProjectLimit(limit)
    }).catch(() => setProjectLimit(DEFAULT_FRONTEND_PROJECT_LIMIT))
  }, [])

  async function remove(project: Project) {
    if (!window.confirm(t('Delete project {name}? This permanently deletes its workspace files.', { name: project.name }))) return
    try {
      await deleteProject(project.project_id)
      if (currentProject === project.project_id) setCurrentProject(null)
      await load()
    } catch (err: any) {
      setError(err.response?.data?.detail || t('Failed to delete project'))
    }
  }

  const active = useMemo(() => projects.find((project) => project.project_id === currentProject), [projects, currentProject])
  const limitReached = user?.role !== 'admin' && projects.length >= projectLimit

  return (
    <div className="space-y-6">
      <section className="flex flex-col gap-3 md:flex-row md:items-end md:justify-between">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">{t('Projects')}</h1>
          <p className="mt-1 text-sm text-muted-foreground">{t('Manage production workspaces, schedules, and collaborators.')}</p>
        </div>
        <div className="flex items-center gap-2">
          {active && <Badge variant="brand">{t('Active: {name}', { name: active.name })}</Badge>}
          <span className="text-xs text-muted-foreground">{user?.role === 'admin' ? t('{count} system projects', { count: projects.length }) : t('{count} / {limit} projects', { count: projects.length, limit: projectLimit })}</span>
          <Button onClick={() => setCreateOpen(true)} disabled={limitReached} title={limitReached ? t('Frontend project limit reached') : undefined}><Plus />{t('Create project')}</Button>
        </div>
      </section>

      {error && <div className="rounded-xl border border-destructive/30 bg-destructive/10 p-3 text-sm text-destructive">{error}</div>}

      {projects.length === 0 ? (
        <div className="border border-dashed py-20 text-center text-sm text-muted-foreground">{t('No projects yet.')}</div>
      ) : (
        <div className="grid gap-3 xl:grid-cols-2">
          {projects.map((project) => {
            const canManage = user?.role === 'admin' || project.owner_id === user?.user_id
            return (
              <Card key={project.project_id} className={currentProject === project.project_id ? 'border-primary/60' : ''}>
                <CardContent className="p-5">
                  <div className="flex gap-3">
                    <button className="grid h-10 w-10 flex-none place-items-center rounded-lg bg-primary/10 text-primary" onClick={() => { setCurrentProject(project.project_id); navigate(`/projects/${project.project_id}`) }} aria-label={t('Open project')}><FolderKanban className="h-4 w-4" /></button>
                    <button className="min-w-0 flex-1 text-left" onClick={() => { setCurrentProject(project.project_id); navigate(`/projects/${project.project_id}`) }}>
                      <span className="block font-semibold">{project.name}</span>
                      <span className="mt-1 block text-xs text-muted-foreground">{project.project_type}</span>
                      {project.description && <span className="mt-2 line-clamp-2 block text-sm text-muted-foreground">{project.description}</span>}
                    </button>
                    {canManage && <div className="flex h-fit gap-1">
                      <Button variant="ghost" size="icon" onClick={() => setEditing(project)} aria-label={t('Edit project')}><Pencil /></Button>
                      <Button variant="ghost" size="icon" onClick={() => remove(project)} aria-label={t('Delete project')}><Trash2 className="text-destructive" /></Button>
                    </div>}
                  </div>
                  <div className="mt-4 flex flex-wrap items-center gap-2 border-t pt-3 text-xs text-muted-foreground">
                    <span className="inline-flex items-center gap-1"><Users className="h-3.5 w-3.5" />{Object.keys(project.members || {}).length} {t('members')}</span>
                    <span className="inline-flex items-center gap-1"><HardDrive className="h-3.5 w-3.5" />{t('Storage used')}: {formatBytes(project.storage_bytes)}</span>
                    <Schedule project={project} />
                    {canManage && <Button variant="outline" size="sm" className="ml-auto" onClick={() => setMemberProject(project)}><UserPlus />{t('Add collaborator')}</Button>}
                  </div>
                </CardContent>
              </Card>
            )
          })}
        </div>
      )}

      {createOpen && <ProjectModal title={t('Create project')} submitLabel={t('Create project')} onClose={() => setCreateOpen(false)} onSubmit={async (draft) => {
        if (user?.role !== 'admin' && projects.length >= projectLimit) throw new Error(t('Project participation limit reached'))
        const project = await createProject(draft)
        setCurrentProject(project.project_id)
        setCreateOpen(false)
        setProjects((items) => [...items, project])
        setError(null)
      }} />}
      {editing && <ProjectModal title={t('Edit project')} submitLabel={t('Save changes')} initial={editing} onClose={() => setEditing(null)} onSubmit={async (draft) => {
        await updateProject(editing.project_id, draft)
        setEditing(null)
        await load()
      }} />}
      {memberProject && <CollaboratorModal project={memberProject} onClose={() => setMemberProject(null)} onChanged={load} />}
    </div>
  )
}

function Schedule({ project }: { project: Project }) {
  const { t } = useLanguage()
  const end = project.target_end_date ? new Date(`${project.target_end_date}T00:00:00`) : null
  const days = end ? Math.ceil((end.getTime() - new Date().setHours(0, 0, 0, 0)) / 86_400_000) : null
  const remainingDays = days ?? 0
  return <span className="inline-flex items-center gap-1"><CalendarDays className="h-3.5 w-3.5" />{project.target_end_date ? (remainingDays >= 0 ? t('{days} days remaining', { days: remainingDays }) : t('{days} days overdue', { days: Math.abs(remainingDays) })) : t('No target end date')}</span>
}

function formatBytes(bytes: number | undefined) {
  const value = Math.max(0, bytes || 0)
  if (value < 1024) return `${value} B`
  const units = ['KB', 'MB', 'GB', 'TB']
  const exponent = Math.min(Math.floor(Math.log(value) / Math.log(1024)), units.length)
  return `${(value / 1024 ** exponent).toFixed(value / 1024 ** exponent >= 10 ? 0 : 1)} ${units[exponent - 1]}`
}

function ProjectModal({ title, submitLabel, initial, onClose, onSubmit }: { title: string; submitLabel: string; initial?: Project; onClose: () => void; onSubmit: (draft: ProjectDraft) => Promise<void> }) {
  const { t } = useLanguage()
  const [draft, setDraft] = useState<ProjectDraft>(initial ? { name: initial.name, project_type: initial.project_type, description: initial.description, start_date: initial.start_date || '', target_end_date: initial.target_end_date || '' } : emptyDraft())
  const [error, setError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)
  async function submit(event: FormEvent) {
    event.preventDefault(); setSaving(true); setError(null)
    try { await onSubmit(draft) } catch (err: any) { setError(projectErrorMessage(err, t('Failed to save project'))) } finally { setSaving(false) }
  }
  return <Modal title={title} onClose={onClose}><form className="space-y-4" onSubmit={submit}>
    {error && <p className="text-sm text-destructive">{error}</p>}
    <Field label={t('Project name')}><Input value={draft.name} onChange={(e) => setDraft({ ...draft, name: e.target.value })} required /></Field>
    <Field label={t('Project type')}><select className="h-10 w-full rounded-xl border bg-background px-3 text-sm" value={draft.project_type} onChange={(e) => setDraft({ ...draft, project_type: e.target.value })}><option value="vertical_drama">{t('Vertical drama')}</option><option value="horizontal_drama">{t('Horizontal drama')}</option><option value="film">{t('Film')}</option><option value="short">{t('Short')}</option></select></Field>
    <Field label={t('Description')}><Textarea value={draft.description} onChange={(e) => setDraft({ ...draft, description: e.target.value })} /></Field>
    <div className="grid gap-4 sm:grid-cols-2"><Field label={t('Start date')}><Input type="date" value={draft.start_date} onChange={(e) => setDraft({ ...draft, start_date: e.target.value })} /></Field><Field label={t('Target end date')}><Input type="date" value={draft.target_end_date} onChange={(e) => setDraft({ ...draft, target_end_date: e.target.value })} /></Field></div>
    {initial && <p className="text-xs text-muted-foreground">{t('Created on {date}', { date: new Date(initial.created_at).toLocaleDateString() })}</p>}
    <div className="flex justify-end gap-2"><Button type="button" variant="outline" onClick={onClose} disabled={saving}>{t('Cancel')}</Button><Button type="submit" disabled={saving}>{saving ? t('Saving…') : submitLabel}</Button></div>
  </form></Modal>
}

function projectErrorMessage(error: any, fallback: string) {
  const detail = error?.response?.data?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) return detail.map((item) => item?.msg).filter(Boolean).join('; ') || fallback
  return error?.message || fallback
}

function CollaboratorModal({ project, onClose, onChanged }: { project: Project; onClose: () => void; onChanged: () => Promise<void> }) {
  const { t } = useLanguage()
  const [email, setEmail] = useState('')
  const [role, setRole] = useState<'editor' | 'viewer'>('editor')
  const [capabilities, setCapabilities] = useState<ProjectCapability[]>([])
  const [error, setError] = useState<string | null>(null)
  const toggle = (capability: ProjectCapability, checked: boolean) => setCapabilities((items) => checked ? [...items, capability] : items.filter((item) => item !== capability))
  async function add(event: FormEvent) { event.preventDefault(); setError(null); try { await addProjectMember(project.project_id, email, role, capabilities); await onChanged(); onClose() } catch (err: any) { setError(err.response?.data?.detail || t('Failed to add member')) } }
  async function update(member: ProjectMember, nextRole: 'editor' | 'viewer', nextCapabilities: ProjectCapability[]) { try { await updateProjectMember(project.project_id, member.user_id, nextRole, nextCapabilities); await onChanged() } catch (err: any) { setError(err.response?.data?.detail || t('Failed to update collaborator')) } }
  async function remove(member: ProjectMember) { if (!window.confirm(t('Remove this collaborator?'))) return; try { await removeProjectMember(project.project_id, member.user_id); await onChanged() } catch (err: any) { setError(err.response?.data?.detail || t('Failed to remove collaborator')) } }
  return <Modal title={t('Collaborators')} onClose={onClose}><div className="space-y-5">{error && <p className="text-sm text-destructive">{error}</p>}
    <form className="space-y-3 border-b pb-5" onSubmit={add}><Input type="email" placeholder={t('Member email')} value={email} onChange={(e) => setEmail(e.target.value)} required /><RoleSelect value={role} onChange={setRole} /><CapabilityChecks values={capabilities} onChange={toggle} /><Button><UserPlus />{t('Add collaborator')}</Button></form>
    <div className="space-y-3">{Object.values(project.members).map((member) => <MemberRow key={member.user_id} member={member} profile={project.member_profiles?.[member.user_id]} onUpdate={update} onRemove={remove} />)}</div>
  </div></Modal>
}

function MemberRow({ member, profile, onUpdate, onRemove }: { member: ProjectMember; profile?: { username: string; nickname: string; email: string }; onUpdate: (member: ProjectMember, role: 'editor' | 'viewer', capabilities: ProjectCapability[]) => void; onRemove: (member: ProjectMember) => void }) {
  const { t } = useLanguage(); const owner = member.role === 'owner'; const [role, setRole] = useState<'editor' | 'viewer'>(member.role === 'viewer' ? 'viewer' : 'editor'); const [caps, setCaps] = useState<ProjectCapability[]>(member.capabilities)
  const displayName = profile?.nickname || profile?.username || t('Unknown collaborator')
  const username = profile?.username || ''
  if (owner) return <div className="rounded-lg border p-3 text-sm"><strong>{displayName}</strong>{username && <span className="ml-2 text-xs text-muted-foreground">@{username}</span>}<Badge className="ml-2" variant="secondary">{t('Owner')}</Badge></div>
  return <div className="rounded-lg border p-3"><div className="mb-2 flex items-center justify-between gap-2"><span className="min-w-0"><span className="block truncate text-sm font-medium">{displayName}</span>{username && <span className="block truncate text-xs text-muted-foreground">@{username}</span>}</span><Button variant="ghost" size="icon-sm" onClick={() => onRemove(member)} aria-label={t('Remove collaborator')}><Trash2 className="text-destructive" /></Button></div><RoleSelect value={role} onChange={setRole} /><div className="mt-2"><CapabilityChecks values={caps} onChange={(capability, checked) => setCaps((items) => checked ? [...items, capability] : items.filter((item) => item !== capability))} /></div><Button className="mt-3" size="sm" variant="outline" onClick={() => onUpdate(member, role, caps)}>{t('Save permissions')}</Button></div>
}

function RoleSelect({ value, onChange }: { value: 'editor' | 'viewer'; onChange: (value: 'editor' | 'viewer') => void }) { const { t } = useLanguage(); return <select className="h-9 w-full rounded-lg border bg-background px-3 text-sm" value={value} onChange={(e) => onChange(e.target.value as 'editor' | 'viewer')}><option value="editor">{t('Editor')}</option><option value="viewer">{t('Viewer')}</option></select> }
function CapabilityChecks({ values, onChange }: { values: ProjectCapability[]; onChange: (capability: ProjectCapability, checked: boolean) => void }) { const { t } = useLanguage(); return <fieldset className="grid grid-cols-2 gap-2 text-xs">{CAPABILITIES.map(([capability, label]) => <label key={capability} className="flex items-center gap-1.5"><input type="checkbox" checked={values.includes(capability)} onChange={(e) => onChange(capability, e.target.checked)} />{t(label)}</label>)}</fieldset> }
function Field({ label, children }: { label: string; children: ReactNode }) { return <label className="block space-y-1.5"><span className="text-sm font-medium">{label}</span>{children}</label> }
function Modal({ title, children, onClose }: { title: string; children: ReactNode; onClose: () => void }) { return <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4 backdrop-blur-sm" role="dialog" aria-modal="true"><div className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-lg border bg-background p-5 shadow-xl"><div className="mb-5 flex items-center justify-between gap-3"><h2 className="text-lg font-semibold">{title}</h2><Button variant="ghost" size="icon" onClick={onClose} aria-label="Close"><X /></Button></div>{children}</div></div> }
