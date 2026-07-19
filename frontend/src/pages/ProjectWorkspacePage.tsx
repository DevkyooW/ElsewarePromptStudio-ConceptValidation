import { ChangeEvent, FormEvent, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft, Bot, BookOpen, Download, FileText, FolderOpen, ImagePlus, Info, Link2, Monitor, Sparkles, Terminal, Trash2, Upload, Users, WandSparkles, X } from 'lucide-react'
import { Button } from '@/components/ui/Button'
import { Badge } from '@/components/ui/Badge'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/Card'
import { Input } from '@/components/ui/Input'
import { Textarea } from '@/components/ui/Textarea'
import {
  addKnowledge,
  addAssetAssociation,
  analyzeScript,
  downloadAsset,
  downloadAssets,
  downloadKnowledge,
  downloadProject,
  downloadProjectScope,
  downloadPrompts,
  downloadScript,
  generatePrompt,
  getWorkspace,
  getProject,
  getAgentRun,
  getAssetCatalog,
  importScript,
  runScriptAnalysisAgent,
  removeAssetAssociation,
  saveScript,
  uploadAsset,
  updateAssetAssociation,
  type Workspace,
  type Project,
  type ProjectCapability,
  type AgentRun,
  type AssetCatalog,
} from '@/api/projects'
import { useAppStore } from '@/stores/appStore'
import { useLanguage } from '@/i18n/LanguageProvider'
import { productionConfigFrom, projectWorkingLanguage } from '@/lib/projectConfig'

type Tab = 'details' | 'script' | 'breakdown' | 'knowledge' | 'assets' | 'prompts'

const tabs: Array<{ id: Tab; label: string; icon: typeof FileText }> = [
  { id: 'details', label: 'Project details', icon: Info },
  { id: 'script', label: 'Script', icon: FileText },
  { id: 'breakdown', label: 'Breakdown', icon: WandSparkles },
  { id: 'knowledge', label: 'Knowledge', icon: BookOpen },
  { id: 'assets', label: 'Assets', icon: FolderOpen },
  { id: 'prompts', label: 'Generated prompts', icon: Sparkles },
]

export function ProjectWorkspacePage() {
  const { t } = useLanguage()
  const { projectId } = useParams()
  const { setCurrentProject } = useAppStore()
  const [workspace, setWorkspace] = useState<Workspace | null>(null)
  const [project, setProject] = useState<Project | null>(null)
  const [capabilities, setCapabilities] = useState<ProjectCapability[]>([])
  const [tab, setTab] = useState<Tab>('script')
  const [title, setTitle] = useState('')
  const [script, setScript] = useState('')
  const [knowledgeTitle, setKnowledgeTitle] = useState('')
  const [knowledgeContent, setKnowledgeContent] = useState('')
  const [knowledgeKind, setKnowledgeKind] = useState('general')
  const [knowledgeTags, setKnowledgeTags] = useState('')
  const [knowledgeAssetIds, setKnowledgeAssetIds] = useState<string[]>([])
  const [selectedAssets, setSelectedAssets] = useState<string[]>([])
  const [assetCatalog, setAssetCatalog] = useState<AssetCatalog | null>(null)
  const [activeAssetId, setActiveAssetId] = useState<string>('')
  const [association, setAssociation] = useState({ episode_start: '', episode_end: '', scene_id: '', knowledge_id: '', entity_type: 'asset', entity_title: '' })
  const [scopeEpisodes, setScopeEpisodes] = useState<number[]>([])
  const [scopeScenes, setScopeScenes] = useState<string[]>([])
  const [editingAssociation, setEditingAssociation] = useState<{ assetId: string; associationId: string } | null>(null)
  const [activeAgentRun, setActiveAgentRun] = useState<AgentRun | null>(null)
  const [outputOpen, setOutputOpen] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [useAiBreakdown, setUseAiBreakdown] = useState(true)
  const [useAiPrompts, setUseAiPrompts] = useState(true)

  async function load() {
    if (!projectId) return
    try {
      const [response, projectData] = await Promise.all([getWorkspace(projectId), getProject(projectId)])
      const next = response.workspace
      setWorkspace(next)
      setProject(projectData)
      setCapabilities(response.capabilities)
      setTitle(next.script.title)
      setScript(next.script.content)
      setCurrentProject(projectId)
      try { setAssetCatalog(await getAssetCatalog(projectId)) } catch { setAssetCatalog(null) }
    } catch (err: any) {
      setError(err.response?.data?.detail || t('Unable to load project workspace'))
    }
  }

  useEffect(() => { load() }, [projectId])

  useEffect(() => {
    if (!projectId || !activeAgentRun || activeAgentRun.status !== 'running') return
    const timer = window.setInterval(async () => {
      try {
        const run = await getAgentRun(projectId, activeAgentRun.run_id)
        setActiveAgentRun(run)
        if (run.status !== 'running') {
          window.clearInterval(timer)
          await load()
        }
      } catch (err: any) {
        setError(err.response?.data?.detail || t('Unable to load AI output'))
        window.clearInterval(timer)
      }
    }, 700)
    return () => window.clearInterval(timer)
  }, [projectId, activeAgentRun?.run_id, activeAgentRun?.status])

  async function saveCurrentScript() {
    if (!projectId || !script.trim()) return
    setBusy(true); setError(null)
    try { setWorkspace(await saveScript(projectId, title, script)) }
    catch (err: any) { setError(err.response?.data?.detail || t('Unable to save script')) }
    finally { setBusy(false) }
  }

  async function runBreakdown() {
    if (!projectId) return
    setBusy(true); setError(null)
    try {
      await saveScript(projectId, title, script)
      setWorkspace(await analyzeScript(projectId, useAiBreakdown))
      setTab('breakdown')
    } catch (err: any) { setError(err.response?.data?.detail || t('Unable to analyze script')) }
    finally { setBusy(false) }
  }

  async function createKnowledge(event: FormEvent) {
    event.preventDefault()
    if (!projectId) return
    setBusy(true); setError(null)
    try {
      await addKnowledge(projectId, knowledgeTitle, knowledgeContent, knowledgeKind, knowledgeTags.split(','), knowledgeAssetIds)
      setKnowledgeTitle(''); setKnowledgeContent(''); setKnowledgeTags(''); setKnowledgeAssetIds([])
      await load()
    } catch (err: any) { setError(err.response?.data?.detail || t('Unable to save knowledge')) }
    finally { setBusy(false) }
  }

  async function addAsset(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0]
    if (!projectId || !file) return
    setBusy(true); setError(null)
    try {
      const asset = await uploadAsset(projectId, file)
      if (association.episode_start || association.scene_id || association.knowledge_id || association.entity_title) await saveAssociation(asset.asset_id)
      await load()
    }
    catch (err: any) { setError(err.response?.data?.detail || t('Unable to upload asset')) }
    finally { setBusy(false); event.target.value = '' }
  }

  async function saveAssociation(assetId = activeAssetId) {
    if (!projectId || !assetId) return
    const payload = {
      episode_start: association.episode_start ? Number(association.episode_start) : null,
      episode_end: association.episode_end ? Number(association.episode_end) : null,
      scene_id: association.scene_id || null,
      knowledge_id: association.knowledge_id || null,
      entity_type: association.entity_type as 'character' | 'scene' | 'prop' | 'voice_reference' | 'asset',
      entity_title: association.entity_title,
    }
    if (editingAssociation && editingAssociation.assetId === assetId) await updateAssetAssociation(projectId, assetId, editingAssociation.associationId, payload)
    else await addAssetAssociation(projectId, assetId, payload)
    setAssociation({ episode_start: '', episode_end: '', scene_id: '', knowledge_id: '', entity_type: 'asset', entity_title: '' })
    setEditingAssociation(null)
  }

  async function createAssociation() {
    setBusy(true); setError(null)
    try { await saveAssociation(); await load() }
    catch (err: any) { setError(err.response?.data?.detail || t('Unable to save asset association')) }
    finally { setBusy(false) }
  }

  async function deleteAssociation(assetId: string, associationId: string) {
    if (!projectId) return
    setBusy(true); setError(null)
    try { await removeAssetAssociation(projectId, assetId, associationId); await load() }
    catch (err: any) { setError(err.response?.data?.detail || t('Unable to remove asset association')) }
    finally { setBusy(false) }
  }

  async function importScriptFile(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0]
    if (!projectId || !file) return
    setBusy(true); setError(null)
    try { setWorkspace(await importScript(projectId, file)); setTab('breakdown') }
    catch (err: any) { setError(err.response?.data?.detail || t('Unable to import script')) }
    finally { setBusy(false); event.target.value = '' }
  }

  async function runDownload(action: () => Promise<void>) {
    setBusy(true); setError(null)
    try { await action() }
    catch (err: any) { setError(err.response?.data?.detail || t('Unable to download file')) }
    finally { setBusy(false) }
  }

  async function createPrompt(sceneId: string, shotId?: string) {
    if (!projectId) return
    setBusy(true); setError(null)
    try { await generatePrompt(projectId, sceneId, shotId, useAiPrompts); await load(); setTab('prompts') }
    catch (err: any) { setError(err.response?.data?.detail || t('Unable to generate prompt')) }
    finally { setBusy(false) }
  }

  async function runAgentAnalysis() {
    if (!projectId) return
    setBusy(true); setError(null)
    try { setActiveAgentRun(await runScriptAnalysisAgent(projectId)); setOutputOpen(true) }
    catch (err: any) { setError(err.response?.data?.detail || t('Unable to run script analysis agent')) }
    finally { setBusy(false) }
  }

  const can = (capability: ProjectCapability) => capabilities.includes(capability)

  if (!workspace) return <div className="py-16 text-center text-sm text-muted-foreground">{t('Loading project workspace...')}</div>

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center gap-3">
        <Link to="/projects"><Button variant="ghost" size="icon" aria-label={t('Back to projects')}><ArrowLeft /></Button></Link>
        <div className="min-w-0 flex-1"><h1 className="text-2xl font-bold">{t('Project workspace')}</h1><p className="text-sm text-muted-foreground">{t('Build source material, generate prompts, then assess the generated baseline.')}</p></div>
        <div className="flex gap-2"><Button variant="outline" onClick={() => projectId && runDownload(() => downloadProject(projectId))} disabled={busy}><Download />{t('Download project')}</Button>{activeAgentRun && <Button variant="outline" onClick={() => setOutputOpen(true)}><Terminal />{t('View AI output')}</Button>}<Link to="/annotations"><Button variant="outline"><FileText />{t('Open annotations')}</Button></Link></div>
      </div>

      {error && <div className="rounded-xl border border-destructive/30 bg-destructive/10 p-3 text-sm text-destructive">{error}</div>}

      <div className="flex flex-wrap gap-2 border-b pb-3">
        {tabs.map(({ id, label, icon: Icon }) => <Button key={id} variant={tab === id ? 'default' : 'ghost'} size="sm" onClick={() => setTab(id)}><Icon />{t(label)}</Button>)}
      </div>

      {tab === 'details' && project && <ProjectDetails project={project} />}

      {tab === 'script' && <Card><CardHeader><CardTitle>{t('Script source')}</CardTitle></CardHeader><CardContent className="space-y-4">
        <div className="grid gap-3 rounded-xl border bg-muted/30 p-4 text-sm sm:grid-cols-3">
          <div><p className="text-xs text-muted-foreground">{t('Active source revision')}</p><p className="mt-1 font-medium">{workspace.script_revisions.find((item) => item.revision_id === workspace.active_script_revision_id)?.revision_number ? `#${workspace.script_revisions.find((item) => item.revision_id === workspace.active_script_revision_id)?.revision_number}` : t('Not set')} · {t('Immutable')}</p></div>
          <div><p className="text-xs text-muted-foreground">{t('Exact source anchors')}</p><p className="mt-1 font-medium">{workspace.source_registry.strict_anchors.length}</p></div>
          <div><p className="text-xs text-muted-foreground">{t('Scene source variants')}</p><p className="mt-1 font-medium">{workspace.source_registry.scene_mentions.length}</p></div>
          <p className="text-xs text-muted-foreground sm:col-span-3">{t('Saving creates a new immutable source revision. Character names and dialogue remain exact; scene and special-term variants may be mapped without overwriting their original wording.')}</p>
        </div>
        <Input placeholder={t('Script title')} value={title} onChange={(e) => setTitle(e.target.value)} disabled={!can('script:write')} />
        <Textarea className="min-h-[360px]" placeholder={t('Paste or write the script. Separate scenes with blank lines.')} value={script} onChange={(e) => setScript(e.target.value)} disabled={!can('script:write')} />
        <div className="flex flex-wrap gap-3">{can('script:write') && <label className="inline-flex h-10 cursor-pointer items-center gap-2 rounded-xl border px-3 text-sm font-medium"><Upload className="h-4 w-4" />{t('Import script')}<Input className="hidden" type="file" accept=".pdf,.txt,.doc,.docx,.md,.markdown" onChange={importScriptFile} /></label>}{can('script:read') && <Button variant="outline" onClick={() => projectId && runDownload(() => downloadScript(projectId))} disabled={busy}><Download />{t('Download script')}</Button>}{can('script:write') && <Button onClick={saveCurrentScript} disabled={busy || !script.trim()}>{t('Save script')}</Button>}{can('script:write') && <label className="inline-flex items-center gap-2 text-sm"><input type="checkbox" checked={useAiBreakdown} onChange={(e) => setUseAiBreakdown(e.target.checked)} />{t('Use AI')}</label>}{can('script:write') && <Button variant="outline" onClick={runBreakdown} disabled={busy || !script.trim()}><WandSparkles />{t('Analyze and break down')}</Button>}{can('agent:run') && <Button variant="secondary" onClick={runAgentAnalysis} disabled={busy || !script.trim()}><Bot />{t('AI script analysis')}</Button>}</div>
      </CardContent></Card>}

      {tab === 'breakdown' && <div className="space-y-4">{workspace.scenes.length === 0 ? <Card><CardContent className="py-16 text-center text-sm text-muted-foreground">{t('Save a script and run analysis to create scene and shot breakdowns.')}</CardContent></Card> : <><label className="inline-flex items-center gap-2 text-sm"><input type="checkbox" checked={useAiPrompts} onChange={(e) => setUseAiPrompts(e.target.checked)} />{t('Use AI')}</label>{workspace.scenes.map((scene) => <Card key={scene.scene_id}><CardHeader><CardTitle>{t('Scene {number}: {title}', { number: scene.scene_number, title: scene.title })}</CardTitle><p className="text-sm text-muted-foreground">{scene.summary}</p></CardHeader><CardContent className="space-y-3">{scene.shots.map((shot) => <div key={shot.shot_id} className="flex flex-col gap-3 border-t pt-3 md:flex-row md:items-center"><div className="min-w-0 flex-1"><p className="font-medium">{t('Shot {order} · {camera}', { order: shot.order, camera: shot.camera })}</p><p className="text-sm text-muted-foreground">{shot.description}</p></div>{can('prompts:write') && <Button size="sm" onClick={() => createPrompt(scene.scene_id, shot.shot_id)} disabled={busy}><Sparkles />{t('Generate prompt')}</Button>}</div>)}</CardContent></Card>)}</>}</div>}

      {tab === 'knowledge' && <div className="grid gap-6 lg:grid-cols-[360px_1fr]"><Card><CardHeader><CardTitle>{t('New knowledge entry')}</CardTitle></CardHeader><CardContent><form className="space-y-3" onSubmit={createKnowledge}><Input required placeholder={t('Title')} value={knowledgeTitle} onChange={(e) => setKnowledgeTitle(e.target.value)} /><select className="h-10 w-full rounded-xl border bg-background px-3 text-sm" value={knowledgeKind} onChange={(event) => setKnowledgeKind(event.target.value)}>{['general', 'character', 'relationship', 'plot', 'asset', 'setting', 'style'].map((kind) => <option key={kind} value={kind}>{t(`Knowledge kind: ${kind}`)}</option>)}</select><Textarea required placeholder={t('Characters, world setting, visual style, rules...')} value={knowledgeContent} onChange={(e) => setKnowledgeContent(e.target.value)} /><Input placeholder={t('Tags, separated by commas')} value={knowledgeTags} onChange={(e) => setKnowledgeTags(e.target.value)} />{workspace.assets.length > 0 && <fieldset className="space-y-2"><legend className="text-sm font-medium">{t('Linked assets')}</legend>{workspace.assets.map((asset) => <label className="flex items-center gap-2 text-sm" key={asset.asset_id}><input type="checkbox" checked={knowledgeAssetIds.includes(asset.asset_id)} onChange={(event) => setKnowledgeAssetIds((current) => event.target.checked ? [...current, asset.asset_id] : current.filter((id) => id !== asset.asset_id))} />{asset.filename}</label>)}</fieldset>}<Button className="w-full" disabled={busy}>{t('Add entry')}</Button></form></CardContent></Card><div className="space-y-3"><Button variant="outline" onClick={() => projectId && runDownload(() => downloadKnowledge(projectId))} disabled={busy}><Download />{t('Download knowledge base')}</Button>{workspace.knowledge.length === 0 ? <Card><CardContent className="py-12 text-center text-sm text-muted-foreground">{t('No knowledge entries yet.')}</CardContent></Card> : workspace.knowledge.map((item) => <Card key={item.knowledge_id}><CardContent className="p-5"><div className="flex items-center justify-between gap-3"><p className="font-semibold">{item.title}</p><span className="text-xs text-muted-foreground">{t(`Knowledge kind: ${item.kind || 'general'}`)}</span></div><p className="mt-2 whitespace-pre-wrap text-sm text-muted-foreground">{item.content}</p><p className="mt-3 text-xs text-muted-foreground">{item.tags.join(' · ')}</p>{item.asset_ids.length > 0 && <p className="mt-1 text-xs text-primary">{t('Linked assets')}: {item.asset_ids.map((id) => workspace.assets.find((asset) => asset.asset_id === id)?.filename).filter(Boolean).join(' · ')}</p>}</CardContent></Card>)}</div></div>}

      {tab === 'assets' && <div className="space-y-4">
        <Card><CardHeader><CardTitle>{t('Asset library')}</CardTitle></CardHeader><CardContent className="space-y-4">
          <div className="grid gap-3 lg:grid-cols-2"><label className="flex cursor-pointer items-center justify-center gap-2 rounded-xl border border-dashed p-6 text-sm text-muted-foreground hover:bg-accent"><ImagePlus />{t('Upload and associate asset')}<Input className="hidden" type="file" accept="image/*,audio/*,video/*" onChange={addAsset} /></label><div className="rounded-xl border p-3 text-sm text-muted-foreground">{t('Select an existing asset below to add another episode, scene, character, prop, or voice-reference association.')}</div></div>
          {assetCatalog && <div className="grid gap-3 rounded-xl border bg-muted/20 p-4 md:grid-cols-2"><select className="h-10 rounded-xl border bg-background px-3 text-sm" value={association.episode_start} onChange={(event) => setAssociation((value) => ({ ...value, episode_start: event.target.value }))}><option value="">{t('Start episode')}</option>{assetCatalog.episodes.map((episode) => <option key={episode} value={episode}>{t('Episode {episode}', { episode })}</option>)}</select><select className="h-10 rounded-xl border bg-background px-3 text-sm" value={association.episode_end} onChange={(event) => setAssociation((value) => ({ ...value, episode_end: event.target.value }))}><option value="">{t('End episode')}</option>{assetCatalog.episodes.map((episode) => <option key={episode} value={episode}>{t('Episode {episode}', { episode })}</option>)}</select><select className="h-10 rounded-xl border bg-background px-3 text-sm" value={association.scene_id} onChange={(event) => setAssociation((value) => ({ ...value, scene_id: event.target.value }))}><option value="">{t('Specific scene (optional)')}</option>{assetCatalog.scenes.map((scene) => <option key={scene.scene_id} value={scene.scene_id}>{t('Episode {episode}', { episode: scene.episode })} · {t('Scene {number}: {title}', { number: scene.scene_number, title: scene.title })}</option>)}</select><select className="h-10 rounded-xl border bg-background px-3 text-sm" value={association.knowledge_id} onChange={(event) => { const item = assetCatalog.knowledge.find((knowledge) => knowledge.knowledge_id === event.target.value); setAssociation((value) => ({ ...value, knowledge_id: event.target.value, entity_title: item?.title || value.entity_title })) }}><option value="">{t('Knowledge target (optional)')}</option>{assetCatalog.knowledge.map((item) => <option key={item.knowledge_id} value={item.knowledge_id}>{t(`Knowledge kind: ${item.kind}`)} · {item.title}</option>)}</select><select className="h-10 rounded-xl border bg-background px-3 text-sm" value={association.entity_type} onChange={(event) => setAssociation((value) => ({ ...value, entity_type: event.target.value }))}>{['character', 'scene', 'prop', 'voice_reference', 'asset'].map((type) => <option key={type} value={type}>{t(`Asset link: ${type}`)}</option>)}</select><Input placeholder={t('Association title')} value={association.entity_title} onChange={(event) => setAssociation((value) => ({ ...value, entity_title: event.target.value }))} />{activeAssetId && <Button onClick={createAssociation} disabled={busy}><Link2 />{t(editingAssociation ? 'Save association changes' : 'Add association to selected asset')}</Button>}</div>}
          {selectedAssets.length > 0 && <Button variant="outline" onClick={() => projectId && runDownload(() => downloadAssets(projectId, selectedAssets))} disabled={busy}><Download />{t('Download selected assets')} ({selectedAssets.length})</Button>}
        </CardContent></Card>
        {assetCatalog && <Card><CardHeader><CardTitle>{t('Scoped material download')}</CardTitle></CardHeader><CardContent className="space-y-3"><div className="flex flex-wrap gap-2">{assetCatalog.episodes.map((episode) => <label className="rounded-xl border px-3 py-2 text-sm" key={episode}><input className="mr-2" type="checkbox" checked={scopeEpisodes.includes(episode)} onChange={(event) => setScopeEpisodes((current) => event.target.checked ? [...current, episode] : current.filter((item) => item !== episode))} />{t('Episode {episode}', { episode })}</label>)}</div><select multiple className="min-h-28 w-full rounded-xl border bg-background p-2 text-sm" value={scopeScenes} onChange={(event) => setScopeScenes(Array.from(event.target.selectedOptions, (option) => option.value))}>{assetCatalog.scenes.map((scene) => <option key={scene.scene_id} value={scene.scene_id}>{t('Episode {episode}', { episode: scene.episode })} · {t('Scene {number}: {title}', { number: scene.scene_number, title: scene.title })}</option>)}</select><Button variant="outline" onClick={() => projectId && runDownload(() => downloadProjectScope(projectId, scopeEpisodes, scopeScenes))} disabled={busy || (!scopeEpisodes.length && !scopeScenes.length)}><Download />{t('Download selected episodes or scenes')}</Button></CardContent></Card>}
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{workspace.assets.map((asset) => <Card key={asset.asset_id} className={activeAssetId === asset.asset_id ? 'border-primary' : ''}><CardContent className="p-4"><div className="flex items-start gap-2"><input type="checkbox" aria-label={t('Select asset')} checked={selectedAssets.includes(asset.asset_id)} onChange={(event) => setSelectedAssets((current) => event.target.checked ? [...current, asset.asset_id] : current.filter((id) => id !== asset.asset_id))} /><button className="min-w-0 flex-1 text-left" onClick={() => setActiveAssetId(asset.asset_id)}><p className="truncate font-medium">{asset.filename}</p><p className="mt-1 text-xs text-muted-foreground">{asset.media_type} · {(asset.size_bytes / 1024 / 1024).toFixed(2)} MB</p></button></div><div className="mt-3 space-y-1">{asset.associations.map((item) => <div className="flex items-center justify-between gap-2 text-xs text-muted-foreground" key={item.association_id}><button className="min-w-0 flex-1 text-left hover:text-foreground" onClick={() => { setActiveAssetId(asset.asset_id); setEditingAssociation({ assetId: asset.asset_id, associationId: item.association_id }); setAssociation({ episode_start: item.episode_start?.toString() || '', episode_end: item.episode_end?.toString() || '', scene_id: item.scene_id || '', knowledge_id: item.knowledge_id || '', entity_type: item.entity_type, entity_title: item.entity_title || '' }) }}>{t(`Asset link: ${item.entity_type}`)} {item.entity_title || ''} {item.episode_start ? `· ${t('Episode {episode}', { episode: item.episode_start })}${item.episode_end && item.episode_end !== item.episode_start ? `-${item.episode_end}` : ''}` : ''}</button><button aria-label={t('Remove association')} onClick={() => deleteAssociation(asset.asset_id, item.association_id)}><Trash2 className="h-3.5 w-3.5" /></button></div>)}</div><Button className="mt-3 w-full" size="sm" variant="outline" onClick={() => projectId && runDownload(() => downloadAsset(projectId, asset.asset_id, asset.filename))} disabled={busy}><Download />{t('Download')}</Button></CardContent></Card>)}</div>
      </div>}

      {tab === 'prompts' && <div className="space-y-4"><Button variant="outline" onClick={() => projectId && runDownload(() => downloadPrompts(projectId))} disabled={busy}><Download />{t('Download prompts')}</Button>{workspace.generated_prompts.length === 0 ? <Card><CardContent className="py-16 text-center text-sm text-muted-foreground">{t('Generate a prompt from a shot. It will automatically become the immutable baseline for an annotation.')}</CardContent></Card> : workspace.generated_prompts.slice().reverse().map((prompt) => <Card key={prompt.prompt_id}><CardHeader><CardTitle>{t('Generated prompt')}</CardTitle><p className="text-xs text-muted-foreground">{new Date(prompt.generated_at).toLocaleString()} {prompt.annotation_id ? `· ${t('Linked to annotation')}` : ''}</p></CardHeader><CardContent><pre className="whitespace-pre-wrap font-sans text-sm leading-6">{prompt.content}</pre></CardContent></Card>)}</div>}
      {outputOpen && activeAgentRun && <AgentOutputDialog run={activeAgentRun} onClose={() => setOutputOpen(false)} />}
    </div>
  )
}

function ProjectDetails({ project }: { project: Project }) {
  const { t } = useLanguage()
  const owner = project.member_profiles[project.owner_id]
  const collaborators = Object.values(project.members).filter((member) => member.user_id !== project.owner_id)
  const production = productionConfigFrom(project.config, project.project_type)
  const workingLanguage = projectWorkingLanguage(project.config)
  const productionItems = [
    ['Project working language', t(workingLanguage === 'zh-CN' ? 'Chinese' : 'English')],
    ['Seedance version', production.seedance_version],
    ['Aspect ratio', production.aspect_ratio],
    ['Frame rate', production.frame_rate],
    ['Dialogue language', production.dialogue_language],
    ['Media type', production.media_type ? t(production.media_type) : ''],
    ['Camera body', production.camera_body],
    ['Lens package', production.lens_package],
    ['Color style', production.color_style],
    ['Tonal style', production.tonal_style],
    ['Sound direction', production.sound_direction],
    ['Reference works', production.reference_works.join(' · ')],
    ['Negative directions', production.negative_directions.join(' · ')],
  ].filter(([, value]) => value)
  const displayName = (userId: string) => {
    const profile = project.member_profiles[userId]
    return profile?.nickname || profile?.username || profile?.email || t('Unknown collaborator')
  }
  const formatDate = (value: string | null) => value ? new Date(value).toLocaleDateString() : t('Not set')
  return <div className="space-y-4">
    <Card><CardHeader><CardTitle>{t('Project details')}</CardTitle></CardHeader><CardContent className="grid gap-4 text-sm sm:grid-cols-2 lg:grid-cols-4"><div><p className="text-xs text-muted-foreground">{t('Project type')}</p><p className="mt-1 font-medium">{t(({ vertical_drama: 'Vertical drama', horizontal_drama: 'Horizontal drama', film: 'Film', short: 'Short' } as Record<string, string>)[project.project_type] || project.project_type)}</p></div><div><p className="text-xs text-muted-foreground">{t('Created at')}</p><p className="mt-1 font-medium">{formatDate(project.created_at)}</p></div><div><p className="text-xs text-muted-foreground">{t('Start date')}</p><p className="mt-1 font-medium">{formatDate(project.start_date)}</p></div><div><p className="text-xs text-muted-foreground">{t('Target end date')}</p><p className="mt-1 font-medium">{formatDate(project.target_end_date)}</p></div>{project.description && <div className="sm:col-span-2 lg:col-span-4"><p className="text-xs text-muted-foreground">{t('Description')}</p><p className="mt-1 whitespace-pre-wrap">{project.description}</p></div>}</CardContent></Card>
    {(production.genres.length > 0 || productionItems.length > 0) && <Card><CardHeader><CardTitle>{t('Production settings')}</CardTitle></CardHeader><CardContent className="space-y-4">{production.genres.length > 0 && <div><p className="text-xs text-muted-foreground">{t('Genres')}</p><div className="mt-2 flex flex-wrap gap-2">{production.genres.map((genre) => <Badge key={genre} variant="secondary">{t(`Genre: ${genre}`)}</Badge>)}</div></div>}<div className="grid gap-4 text-sm sm:grid-cols-2 lg:grid-cols-3">{productionItems.map(([label, value]) => <div key={label}><p className="text-xs text-muted-foreground">{t(label)}</p><p className="mt-1 whitespace-pre-wrap font-medium">{value}</p></div>)}</div></CardContent></Card>}
    <div className="grid gap-4 lg:grid-cols-2"><Card><CardHeader><CardTitle>{t('Project creator')}</CardTitle></CardHeader><CardContent><div className="flex items-center gap-3"><div className="grid h-9 w-9 place-items-center rounded-full bg-primary/10 text-primary"><Users className="h-4 w-4" /></div><div><p className="font-medium">{owner?.nickname || owner?.username || owner?.email || displayName(project.owner_id)}</p>{owner?.username && <p className="text-xs text-muted-foreground">@{owner.username}</p>}</div></div></CardContent></Card><Card><CardHeader><CardTitle>{t('Collaborators')}</CardTitle></CardHeader><CardContent>{collaborators.length === 0 ? <p className="text-sm text-muted-foreground">{t('No collaborators')}</p> : <div className="space-y-3">{collaborators.map((member) => <div className="flex items-center justify-between gap-3 text-sm" key={member.user_id}><span className="font-medium">{displayName(member.user_id)}</span><span className="text-xs text-muted-foreground">{t(member.role)}</span></div>)}</div>}</CardContent></Card></div>
  </div>
}

function AgentOutputDialog({ run, onClose }: { run: AgentRun; onClose: () => void }) {
  const { t } = useLanguage()
  const output = run.output?.map((item) => item.content).join('') || t('Waiting for AI output...')
  return <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4" role="dialog" aria-modal="true"><div className="flex h-[min(80vh,680px)] w-full max-w-4xl flex-col border bg-background shadow-xl"><div className="flex items-center justify-between border-b px-4 py-3"><div className="flex items-center gap-2"><Monitor className="h-4 w-4" /><div><p className="font-semibold">{t('AI run output')}</p><p className="text-xs text-muted-foreground">{run.model} · {t(run.status)}</p></div></div><Button variant="ghost" size="icon" onClick={onClose} aria-label={t('Close')}><X /></Button></div><pre className="flex-1 overflow-auto bg-zinc-950 p-4 font-mono text-xs leading-5 text-zinc-100 whitespace-pre-wrap">{output}</pre>{run.error && <div className="border-t border-destructive/30 bg-destructive/10 p-3 text-sm text-destructive">{run.error}</div>}</div></div>
}
