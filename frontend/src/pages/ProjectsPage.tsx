import { FormEvent, useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Badge } from '@/components/ui/Badge'
import { Button } from '@/components/ui/Button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/Card'
import { Input } from '@/components/ui/Input'
import { Textarea } from '@/components/ui/Textarea'
import { addProjectMember, createProject, listProjects, type Project, type ProjectCapability } from '@/api/projects'
import { useAppStore } from '@/stores/appStore'
import { FolderKanban, Plus, UserPlus } from 'lucide-react'
import { useLanguage } from '@/i18n/LanguageProvider'

export function ProjectsPage() {
  const navigate = useNavigate()
  const { t } = useLanguage()
  const { currentProject, setCurrentProject } = useAppStore()
  const [projects, setProjects] = useState<Project[]>([])
  const [name, setName] = useState('')
  const [projectType, setProjectType] = useState('vertical_drama')
  const [description, setDescription] = useState('')
  const [memberEmail, setMemberEmail] = useState('')
  const [memberRole, setMemberRole] = useState<'editor' | 'viewer'>('editor')
  const [memberCapabilities, setMemberCapabilities] = useState<ProjectCapability[]>([])
  const [error, setError] = useState<string | null>(null)

  async function load() {
    const items = await listProjects()
    setProjects(items)
    if (!currentProject && items[0]) setCurrentProject(items[0].project_id)
  }

  useEffect(() => {
    load()
  }, [])

  async function handleCreate(e: FormEvent) {
    e.preventDefault()
    setError(null)
    try {
      const project = await createProject({ name, project_type: projectType, description })
      setName('')
      setDescription('')
      setCurrentProject(project.project_id)
      await load()
      navigate(`/projects/${project.project_id}`)
    } catch (err: any) {
      setError(err.response?.data?.detail || t('Failed to create project'))
    }
  }

  async function handleAddMember(e: FormEvent) {
    e.preventDefault()
    if (!currentProject) return
    setError(null)
    try {
      await addProjectMember(currentProject, memberEmail, memberRole, memberCapabilities)
      setMemberEmail('')
      setMemberCapabilities([])
      await load()
    } catch (err: any) {
      setError(err.response?.data?.detail || t('Failed to add member'))
    }
  }

  const active = projects.find((p) => p.project_id === currentProject)

  return (
    <div className="space-y-8">
      <section className="flex flex-col gap-3 md:flex-row md:items-end md:justify-between">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">{t('Projects')}</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            {t('Create workspaces for scripts, knowledge bases, prompts, assets, and annotations.')}
          </p>
        </div>
        {active && <Badge variant="brand">{t('Active: {name}', { name: active.name })}</Badge>}
      </section>

      {error && <div className="rounded-2xl border border-destructive/30 bg-destructive/10 p-3 text-sm text-destructive">{error}</div>}

      <div className="grid gap-6 lg:grid-cols-[1fr_380px]">
        <Card>
          <CardHeader>
            <CardTitle>{t('Project list')}</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {projects.length === 0 ? (
              <div className="rounded-2xl border border-dashed py-12 text-center text-sm text-muted-foreground">
                {t('No projects yet.')}
              </div>
            ) : (
              projects.map((project) => (
                <button
                  key={project.project_id}
                  onClick={() => {
                    setCurrentProject(project.project_id)
                    navigate(`/projects/${project.project_id}`)
                  }}
                  className={`flex w-full items-start gap-3 rounded-2xl border p-4 text-left transition-colors ${
                    currentProject === project.project_id ? 'border-primary bg-accent' : 'hover:bg-accent'
                  }`}
                >
                  <span className="grid h-10 w-10 place-items-center rounded-xl bg-primary/10 text-primary">
                    <FolderKanban className="h-4 w-4" />
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="block font-semibold">{project.name}</span>
                    <span className="mt-1 block text-xs text-muted-foreground">{project.project_type}</span>
                    {project.description && (
                      <span className="mt-2 line-clamp-2 block text-sm text-muted-foreground">
                        {project.description}
                      </span>
                    )}
                  </span>
                  <Badge variant="secondary">{Object.keys(project.members).length} {t('members')}</Badge>
                </button>
              ))
            )}
          </CardContent>
        </Card>

        <div className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle>{t('Create project')}</CardTitle>
            </CardHeader>
            <CardContent>
              <form className="space-y-4" onSubmit={handleCreate}>
                <Input placeholder={t('Project name')} value={name} onChange={(e) => setName(e.target.value)} required />
                <select className="h-10 w-full rounded-xl border bg-background px-3 text-sm" value={projectType} onChange={(e) => setProjectType(e.target.value)}>
                  <option value="vertical_drama">{t('Vertical drama')}</option>
                  <option value="horizontal_drama">{t('Horizontal drama')}</option>
                  <option value="film">{t('Film')}</option>
                  <option value="short">{t('Short')}</option>
                </select>
                <Textarea placeholder={t('Description')} value={description} onChange={(e) => setDescription(e.target.value)} />
                <Button className="w-full">
                  <Plus className="h-4 w-4" />
                  {t('Create')}
                </Button>
              </form>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>{t('Add member')}</CardTitle>
            </CardHeader>
            <CardContent>
              <form className="space-y-4" onSubmit={handleAddMember}>
                <Input placeholder={t('Member email')} value={memberEmail} onChange={(e) => setMemberEmail(e.target.value)} disabled={!active} />
                <select className="h-10 w-full rounded-xl border bg-background px-3 text-sm" value={memberRole} onChange={(e) => setMemberRole(e.target.value as 'editor' | 'viewer')} disabled={!active}>
                  <option value="editor">{t('Editor')}</option>
                  <option value="viewer">{t('Viewer')}</option>
                </select>
                <fieldset className="grid grid-cols-2 gap-2 text-xs" disabled={!active}>
                  {([
                    ['script:write', 'Script'], ['knowledge:write', 'Knowledge'], ['assets:write', 'Assets'], ['prompts:write', 'Prompts'], ['annotations:write', 'Annotations'], ['agent:run', 'Agents'],
                  ] as Array<[ProjectCapability, string]>).map(([capability, label]) => (
                    <label key={capability} className="flex items-center gap-1.5 text-muted-foreground"><input type="checkbox" checked={memberCapabilities.includes(capability)} onChange={(event) => setMemberCapabilities((current) => event.target.checked ? [...current, capability] : current.filter((item) => item !== capability))} />{t(label)}</label>
                  ))}
                </fieldset>
                <Button className="w-full" disabled={!active}>
                  <UserPlus className="h-4 w-4" />
                  {t('Add to active project')}
                </Button>
              </form>
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  )
}
