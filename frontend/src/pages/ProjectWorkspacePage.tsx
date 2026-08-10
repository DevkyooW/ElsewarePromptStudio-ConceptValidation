import { ChangeEvent, FormEvent, useEffect, useRef, useState, type ReactNode } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft, Bot, BookOpen, Clapperboard, Download, FileText, Flame, FolderOpen, ImagePlus, Info, Link2, Loader2, MessageSquare, Monitor, Pencil, RotateCcw, Sparkles, Terminal, Trash2, Upload, Users, WandSparkles, X } from 'lucide-react'
import { Button } from '@/components/ui/Button'
import { Badge } from '@/components/ui/Badge'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/Card'
import { Input } from '@/components/ui/Input'
import { Textarea } from '@/components/ui/Textarea'
import {
  addKnowledge,
  addAssetAssociation,
  applyAgentRun,
  analyzeScript,
  activateScriptVersion,
  compareScriptVersions,
  createScriptVersion,
  clearSceneSummaries,
  deleteAllScenes,
  downloadAsset,
  downloadAssets,
  downloadKnowledge,
  downloadProject,
  downloadProjectScope,
  downloadPrompts,
  downloadScript,
  getWorkspace,
  getProject,
  getAgentRun,
  getAssetCatalog,
  importScript,
  createVfxReference,
  deleteVfxReference,
  importVfxLibrary,
  listVfxReferences,
  vfxReferenceFileUrl,
  runScriptAnalysisAgent,
  runSceneAnalysisAgent,
  runScriptRevisionEditAgent,
  runShotDesignAgent,
  runPromptGenerationAgent,
  sendAgentMessage,
  removeAssetAssociation,
  saveScript,
  uploadAsset,
  updateAssetAssociation,
  updateSceneAnalysis,
  type Workspace,
  type Project,
  type ProjectCapability,
  type AgentRun,
  type AssetCatalog,
  type VfxReference,
  type ScriptVersionComparison,
} from '@/api/projects'
import { VfxDraftsPanel } from '@/components/vfx/VfxDraftsPanel'
import { useAppStore } from '@/stores/appStore'
import { useLanguage } from '@/i18n/LanguageProvider'
import { productionConfigFrom, projectWorkingLanguage } from '@/lib/projectConfig'

type Tab = 'details' | 'script' | 'breakdown' | 'knowledge' | 'assets' | 'prompts' | 'vfx'

const tabs: Array<{ id: Tab; label: string; icon: typeof FileText }> = [
  { id: 'details', label: 'Project details', icon: Info },
  { id: 'script', label: 'Script', icon: FileText },
  { id: 'breakdown', label: 'Breakdown', icon: WandSparkles },
  { id: 'knowledge', label: 'Knowledge', icon: BookOpen },
  { id: 'assets', label: 'Assets', icon: FolderOpen },
  { id: 'prompts', label: 'Generated prompts', icon: Sparkles },
  { id: 'vfx', label: 'VFX library', icon: Flame },
]

export function ProjectWorkspacePage() {
  const { t } = useLanguage()
  const { projectId } = useParams()
  const { setCurrentProject } = useAppStore()
  const [workspace, setWorkspace] = useState<Workspace | null>(null)
  const [project, setProject] = useState<Project | null>(null)
  const [capabilities, setCapabilities] = useState<ProjectCapability[]>([])
  const [tab, setTab] = useState<Tab>('script')
  const [vfxReferences, setVfxReferences] = useState<VfxReference[]>([])
  const [vfxName, setVfxName] = useState('')
  const [vfxDescription, setVfxDescription] = useState('')
  const [vfxFamily, setVfxFamily] = useState('')
  const [vfxCategory, setVfxCategory] = useState('custom')
  const [vfxFile, setVfxFile] = useState<File | null>(null)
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
  const [editingScene, setEditingScene] = useState<Workspace['scenes'][number] | null>(null)
  const [manualScene, setManualScene] = useState<Workspace['scenes'][number] | null>(null)
  const [manualPrompt, setManualPrompt] = useState('')
  const [comparisonOpen, setComparisonOpen] = useState(false)
  const [comparisonLeft, setComparisonLeft] = useState('')
  const [comparisonRight, setComparisonRight] = useState('')
  const [comparison, setComparison] = useState<ScriptVersionComparison | null>(null)
  const [comparisonLoading, setComparisonLoading] = useState(false)
  const [scriptAgentPrompt, setScriptAgentPrompt] = useState('')
  const [scriptAgentOpen, setScriptAgentOpen] = useState(false)

  async function loadVfxReferences() {
    if (!projectId) return
    try { setVfxReferences(await listVfxReferences(projectId)) } catch { /* Preserve last known list. */ }
  }

  useEffect(() => { loadVfxReferences() }, [projectId])

  async function load() {
    if (!projectId) return
    try {
      const [response, projectData] = await Promise.all([getWorkspace(projectId), getProject(projectId)])
      const next = response.workspace
      setWorkspace(next)
      setProject(projectData)
      setCapabilities(response.capabilities)
      setTitle(next.script_draft?.title ?? next.script.title)
      setScript(next.script_draft?.content ?? next.script.content)
      setActiveAgentRun((current) => current || next.agent_runs.find((run) => !run.applied_at) || null)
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

  async function startNewScriptVersion() {
    if (!projectId) return
    setBusy(true); setError(null)
    try {
      const next = await createScriptVersion(projectId)
      setWorkspace(next); setTitle(next.script_draft?.title || next.script.title); setScript(next.script_draft?.content || next.script.content)
    } catch (err: any) { setError(err.response?.data?.detail || t('Unable to create script version')) }
    finally { setBusy(false) }
  }

  async function openVersionComparison() {
    if (!projectId || !comparisonLeft || !comparisonRight) return
    setBusy(true); setComparisonLoading(true); setError(null)
    try { setComparison(await compareScriptVersions(projectId, comparisonLeft, comparisonRight)); setComparisonOpen(true) }
    catch (err: any) { setError(err.response?.data?.detail || t('Unable to compare script versions')) }
    finally { setBusy(false); setComparisonLoading(false) }
  }

  async function switchScriptVersion(revisionId: string) {
    if (!projectId || revisionId === workspace?.active_script_revision_id) return
    const rollback = window.confirm(t('Switching script versions may make downstream content inconsistent. Select OK to roll back downstream content, or Cancel to keep it and mark affected scenes for review.'))
    setBusy(true); setError(null)
    try { const next = await activateScriptVersion(projectId, revisionId, rollback); setWorkspace(next); setTitle(next.script.title); setScript(next.script.content) }
    catch (err: any) { setError(err.response?.data?.detail || t('Unable to switch script version')) }
    finally { setBusy(false) }
  }

  async function runBreakdown() {
    if (!projectId) return
    setBusy(true); setError(null)
    try {
      try {
        setWorkspace(await analyzeScript(projectId, false))
      } catch (error: any) {
        const detail = error.response?.data?.detail
        if (detail?.code !== 'breakdown_confirmation_required') throw error
        const diagnostics = detail.diagnostics || {}
        if (!window.confirm(t('Large numbering or duplicate-title repairs were detected ({repairs} repairs across {scenes} scenes). Continue?', { repairs: diagnostics.repair_count || 0, scenes: diagnostics.scene_count || 0 }))) return
        setWorkspace(await analyzeScript(projectId, false, true))
      }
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
    if (workspace?.script_revisions.length && !workspace.script_draft) { setError(t('Create a new script version before importing a replacement file')); event.target.value = ''; return }
    if (workspace?.script_draft && !window.confirm(t('The uploaded file will replace all text in the current draft. Continue?'))) { event.target.value = ''; return }
    setBusy(true); setError(null)
    try { const next = await importScript(projectId, file); setWorkspace(next); setTitle(next.script_draft?.title ?? next.script.title); setScript(next.script_draft?.content ?? next.script.content) }
    catch (err: any) { setError(err.response?.data?.detail || t('Unable to import script')) }
    finally { setBusy(false); event.target.value = '' }
  }

  async function runDownload(action: () => Promise<void>) {
    setBusy(true); setError(null)
    try { await action() }
    catch (err: any) { setError(err.response?.data?.detail || t('Unable to download file')) }
    finally { setBusy(false) }
  }

  async function runAgentAnalysis() {
    if (!projectId) return
    setBusy(true); setError(null)
    try { setActiveAgentRun(await runScriptAnalysisAgent(projectId)); setOutputOpen(true) }
    catch (err: any) { setError(err.response?.data?.detail || t('Unable to run script analysis agent')) }
    finally { setBusy(false) }
  }

  async function runSingleSceneAnalysis(scene: Workspace['scenes'][number]) {
    if (!projectId) return
    setBusy(true); setError(null)
    try { setActiveAgentRun(await runSceneAnalysisAgent(projectId, [scene.scene_number])); setOutputOpen(true) }
    catch (err: any) { setError(err.response?.data?.detail || t('Unable to run scene analysis agent')) }
    finally { setBusy(false) }
  }

  async function runShotDesign(scene: Workspace['scenes'][number]) {
    if (!projectId) return
    setBusy(true); setError(null)
    try { setActiveAgentRun(await runShotDesignAgent(projectId, [scene.scene_id])); setOutputOpen(true) }
    catch (err: any) { setError(err.response?.data?.detail || t('Unable to run shot design agent')) }
    finally { setBusy(false) }
  }

  async function runPromptGeneration() {
    if (!projectId) return
    setBusy(true); setError(null)
    try { setActiveAgentRun(await runPromptGenerationAgent(projectId)); setOutputOpen(true) }
    catch (err: any) { setError(err.response?.data?.detail || t('Unable to run prompt generation agent')) }
    finally { setBusy(false) }
  }

  async function submitVfxReference(event: FormEvent) {
    event.preventDefault()
    if (!projectId || !vfxFile) return
    setBusy(true); setError(null)
    try {
      await createVfxReference(projectId, vfxFile, vfxName, vfxDescription, vfxFamily, vfxCategory)
      setVfxName(''); setVfxDescription(''); setVfxFamily(''); setVfxCategory('custom'); setVfxFile(null)
      await loadVfxReferences()
    } catch (err: any) { setError(err.response?.data?.detail || t('Unable to create VFX reference')) }
    finally { setBusy(false) }
  }

  async function removeVfxReference(referenceId: string) {
    if (!projectId) return
    setBusy(true); setError(null)
    try { await deleteVfxReference(projectId, referenceId); await loadVfxReferences() }
    catch (err: any) { setError(err.response?.data?.detail || t('Unable to delete VFX reference')) }
    finally { setBusy(false) }
  }

  async function runVfxImport(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0]
    event.target.value = ''
    if (!projectId || !file) return
    setBusy(true); setError(null)
    try { setActiveAgentRun(await importVfxLibrary(projectId, file)); setOutputOpen(true) }
    catch (err: any) { setError(err.response?.data?.detail || t('Unable to import VFX archive')) }
    finally { setBusy(false) }
  }

  async function startManualSceneConversation() {
    if (!projectId || !manualScene || !manualPrompt.trim()) return
    setBusy(true); setError(null)
    try {
      setActiveAgentRun(await runSceneAnalysisAgent(projectId, [manualScene.scene_number], manualPrompt, true))
      setManualScene(null); setManualPrompt(''); setOutputOpen(true)
    } catch (err: any) { setError(err.response?.data?.detail || t('Unable to start Agent conversation')) }
    finally { setBusy(false) }
  }

  async function clearAllSummaries() {
    if (!projectId || !window.confirm(t('Clear all scene content summaries?'))) return
    setBusy(true); setError(null)
    try { setWorkspace(await clearSceneSummaries(projectId)) }
    catch (err: any) { setError(err.response?.data?.detail || t('Unable to clear scene summaries')) }
    finally { setBusy(false) }
  }

  async function runScriptRevisionAgent() {
    if (!projectId || !scriptAgentPrompt.trim()) return
    setBusy(true); setError(null)
    try { setActiveAgentRun(await runScriptRevisionEditAgent(projectId, scriptAgentPrompt)); setScriptAgentOpen(false); setScriptAgentPrompt(''); setOutputOpen(true) }
    catch (err: any) { setError(err.response?.data?.detail || t('Unable to start script revision Agent')) }
    finally { setBusy(false) }
  }

  async function removeAllScenes() {
    if (!projectId || !window.confirm(t('Delete all scene entries? This cannot be undone.'))) return
    setBusy(true); setError(null)
    try { setWorkspace(await deleteAllScenes(projectId)) }
    catch (err: any) { setError(err.response?.data?.detail || t('Unable to delete scene entries')) }
    finally { setBusy(false) }
  }

  async function generateAllSceneSummaries() {
    if (!projectId || !workspace || workspace.scenes.length === 0) return
    setBusy(true); setError(null)
    try { setActiveAgentRun(await runSceneAnalysisAgent(projectId)); setOutputOpen(true) }
    catch (err: any) { setError(err.response?.data?.detail || t('Unable to generate scene summaries')) }
    finally { setBusy(false) }
  }

  async function saveSceneChanges(scene: Workspace['scenes'][number]) {
    if (!projectId) return
    setBusy(true); setError(null)
    try { setWorkspace(await updateSceneAnalysis(projectId, scene.scene_id, scene)); setEditingScene(null) }
    catch (err: any) { setError(err.response?.data?.detail || t('Unable to update scene analysis')) }
    finally { setBusy(false) }
  }

  async function ignoreSceneRevisionUpdate(scene: Workspace['scenes'][number]) {
    if (!projectId) return
    setBusy(true); setError(null)
    try { setWorkspace(await updateSceneAnalysis(projectId, scene.scene_id, { revision_alignment_status: 'ignored' })) }
    catch (err: any) { setError(err.response?.data?.detail || t('Unable to align scene version')) }
    finally { setBusy(false) }
  }

  async function applyActiveAgentRun() {
    if (!projectId || !activeAgentRun) return
    setBusy(true); setError(null)
    try {
      let applied
      try {
        applied = await applyAgentRun(projectId, activeAgentRun.run_id)
      } catch (error: any) {
        const detail = error.response?.data?.detail
        if (detail?.code !== 'breakdown_confirmation_required') throw error
        const diagnostics = detail.diagnostics || {}
        if (!window.confirm(t('The semantic breakdown requires substantial repairs or differs greatly from rule detection ({scenes} scenes, {coverage}% source coverage). Continue?', { scenes: diagnostics.scene_count || 0, coverage: Math.round(Number(diagnostics.source_coverage || 0) * 100) }))) return
        applied = await applyAgentRun(projectId, activeAgentRun.run_id, true)
      }
      setWorkspace(applied.workspace); setActiveAgentRun(applied.run); if (applied.run.run_type === 'vfx_import') { loadVfxReferences(); setTab('vfx') } else setTab(applied.run.run_type === 'prompt_generation' ? 'prompts' : 'breakdown')
    } catch (err: any) { setError(err.response?.data?.detail || t('Unable to apply Agent draft')) }
    finally { setBusy(false) }
  }

  async function continueActiveConversation(prompt: string) {
    if (!projectId || !activeAgentRun) return
    setBusy(true); setError(null)
    try { setActiveAgentRun(await sendAgentMessage(projectId, activeAgentRun.run_id, prompt)) }
    catch (err: any) { setError(err.response?.data?.detail || t('Unable to send Agent message')) }
    finally { setBusy(false) }
  }

  const can = (capability: ProjectCapability) => capabilities.includes(capability)
  const scriptEditable = !workspace?.script_revisions.length || Boolean(workspace?.script_draft)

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
        <div className="flex flex-wrap items-center gap-2">{workspace.script_revisions.map((revision) => <Button key={revision.revision_id} size="sm" variant={revision.revision_id === workspace.active_script_revision_id ? 'default' : 'outline'} onClick={() => switchScriptVersion(revision.revision_id)} disabled={busy || Boolean(workspace.script_draft)}>v{revision.revision_number}</Button>)}{workspace.script_draft && <Badge variant="secondary">v{workspace.script_draft.revision_number} · {t('Draft')}</Badge>}<div className="ml-auto flex flex-wrap gap-2">{can('script:write') && workspace.script_revisions.length > 0 && !workspace.script_draft && <Button variant="outline" onClick={startNewScriptVersion} disabled={busy}><FileText />{t('Create new version')}</Button>}{workspace.script_revisions.length > 1 && <Button variant="outline" onClick={() => { setComparisonLeft(workspace.script_revisions[workspace.script_revisions.length - 2]?.revision_id || ''); setComparisonRight(workspace.script_revisions[workspace.script_revisions.length - 1]?.revision_id || '') }} disabled={busy}>{t('Version comparison')}</Button>}</div></div>
        {workspace.script_revisions.length > 1 && <div className="flex flex-wrap gap-2"><select className="h-10 rounded-xl border bg-background px-3 text-sm" value={comparisonLeft} onChange={(e) => setComparisonLeft(e.target.value)}><option value="">{t('Select left version')}</option>{workspace.script_revisions.map((item) => <option value={item.revision_id} key={item.revision_id}>v{item.revision_number}</option>)}</select><select className="h-10 rounded-xl border bg-background px-3 text-sm" value={comparisonRight} onChange={(e) => setComparisonRight(e.target.value)}><option value="">{t('Select right version')}</option>{workspace.script_revisions.map((item) => <option value={item.revision_id} key={item.revision_id}>v{item.revision_number}</option>)}</select><Button variant="outline" onClick={openVersionComparison} disabled={!comparisonLeft || !comparisonRight || comparisonLeft === comparisonRight}>{t('Compare')}</Button></div>}
        <Input placeholder={t('Script title')} value={title} onChange={(e) => setTitle(e.target.value)} disabled={!can('script:write') || !scriptEditable} />
        {workspace.script_draft && scriptEditable ? <InlineDiffEditor before={workspace.script.content} value={script} onChange={setScript} placeholder={t('Paste or write the script. Separate scenes with blank lines.')} /> : <Textarea className="min-h-[360px]" placeholder={t('Paste or write the script. Separate scenes with blank lines.')} value={script} onChange={(e) => setScript(e.target.value)} disabled={!can('script:write') || !scriptEditable} />}
        <div className="flex flex-wrap gap-3">{can('script:write') && scriptEditable && <label className="inline-flex h-10 cursor-pointer items-center gap-2 rounded-xl border px-3 text-sm font-medium"><Upload className="h-4 w-4" />{t('Import script')}<Input className="hidden" type="file" accept=".pdf,.txt,.doc,.docx,.md,.markdown" onChange={importScriptFile} /></label>}{can('script:read') && <Button variant="outline" onClick={() => projectId && runDownload(() => downloadScript(projectId))} disabled={busy}><Download />{t('Download script')}</Button>}{can('script:write') && scriptEditable && <Button onClick={saveCurrentScript} disabled={busy || !script.trim()}>{t('Save and lock version')}</Button>}{can('script:write') && !workspace.script_draft && workspace.active_script_revision_id && <Button variant="outline" onClick={runBreakdown} disabled={busy || !script.trim()}><WandSparkles />{t('Rule-based breakdown')}</Button>}{can('agent:run') && !workspace.script_draft && workspace.active_script_revision_id && <Button variant="secondary" onClick={runAgentAnalysis} disabled={busy || !script.trim()}><Bot />{t('Semantic analysis breakdown')}</Button>}{can('agent:run') && workspace.active_script_revision_id && <Button variant="outline" onClick={() => setScriptAgentOpen(true)} disabled={busy}><MessageSquare />{t('Revise script with Agent')}</Button>}</div>
      </CardContent></Card>}

      {tab === 'breakdown' && <div className="space-y-4">
        <div className="space-y-4"><div><h2 className="text-lg font-semibold">{t('Scene analysis')}</h2><p className="text-sm text-muted-foreground">{t('Script breakdown stops at scenes. Shot design is a separate downstream workflow.')}</p></div>{workspace.scenes.length > 0 && <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border bg-muted/20 p-3"><div className="flex flex-wrap gap-2">{can('script:write') && <Button variant="outline" onClick={clearAllSummaries} disabled={busy}><RotateCcw />{t('Clear all scene summaries')}</Button>}{can('script:write') && <Button variant="destructive" onClick={removeAllScenes} disabled={busy}><Trash2 />{t('Delete all scene entries')}</Button>}</div>{can('agent:run') && <Button className="ml-auto shadow-sm" onClick={generateAllSceneSummaries} disabled={busy}><Sparkles />{t('Generate all scene summaries')}</Button>}</div>}</div>
        {workspace.scenes.length === 0 ? <Card><CardContent className="py-16 text-center text-sm text-muted-foreground">{t('Save a script and detect source scenes first.')}</CardContent></Card> : workspace.scenes.map((scene) => <Card key={scene.scene_id} className={scene.revision_alignment_status === 'needs_review' ? 'border-primary bg-primary/5' : ''}><CardHeader><div className="flex flex-wrap items-start justify-between gap-3"><div><CardTitle>{t('Scene {number}: {title}', { number: scene.scene_number, title: scene.title })}</CardTitle>{scene.revision_alignment_status === 'needs_review' && <Badge className="mt-2">{t('Script version updated · review required')}</Badge>}{scene.location_resolution_status === 'resolved_from_previous' && <Badge className="mt-2" variant="secondary">{t('Resolved from scene {number}: {title}', { number: scene.continuation_of_source_scene_number ?? '', title: scene.resolved_title ?? '' })}</Badge>}</div><div className="flex flex-wrap gap-2">{can('script:write') && <Button size="sm" variant="outline" onClick={() => setEditingScene(scene)}><Pencil />{t('Edit')}</Button>}{can('agent:run') && <Button size="sm" variant="outline" onClick={() => runSingleSceneAnalysis(scene)} disabled={busy}><RotateCcw />{t('Regenerate')}</Button>}{can('agent:run') && <Button size="sm" variant="secondary" onClick={() => { setManualScene(scene); setManualPrompt('') }} disabled={busy}><MessageSquare />{t('Refine with Agent')}</Button>}{scene.revision_alignment_status === 'needs_review' && <Button size="sm" variant="ghost" onClick={() => ignoreSceneRevisionUpdate(scene)} disabled={busy}>{t('Ignore update')}</Button>}{can('agent:run') && scene.summary && <Button size="sm" variant="outline" onClick={() => runShotDesign(scene)} disabled={busy}><Clapperboard />{t('Design shots')}</Button>}</div></div><p className="text-sm text-muted-foreground">{scene.summary || t('No scene analysis yet.')}</p></CardHeader><CardContent className="grid gap-4 text-sm md:grid-cols-2"><SceneField label={t('Narrative goal')} value={scene.narrative_goal} /><SceneField label={t('Conflict')} value={scene.conflict} /><SceneField label={t('Emotional shift')} value={scene.emotional_shift} /><SceneField label={t('Continuity notes')} value={scene.continuity_notes} /><SceneField label={t('Characters')} value={scene.characters?.join(' · ')} /><SceneField label={t('Props and special terms')} value={[...(scene.props || []), ...(scene.special_terms || [])].join(' · ')} /></CardContent>{scene.shots.length > 0 && <div className="border-t px-6 py-4"><p className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">{t('Shots')}</p><div className="space-y-2">{scene.shots.map((shot) => <div className="rounded-lg border bg-muted/20 p-3 text-sm" key={shot.shot_id}><div className="flex flex-wrap items-center gap-2"><Badge variant="secondary">#{shot.order}</Badge><span className="font-medium">{shot.task || shot.description}</span><span className="text-xs text-muted-foreground">{shot.shot_size || shot.camera} · {shot.duration_seconds}s</span></div>{shot.description && shot.description !== shot.task && <p className="mt-1 text-muted-foreground">{shot.description}</p>}{shot.action_chain && <p className="mt-1 text-xs text-muted-foreground">{t('Action')}: {shot.action_chain}</p>}{(shot.dialogue_covered?.length ?? 0) > 0 && <p className="mt-1 text-xs text-primary">{t('Dialogue')}: {shot.dialogue_covered?.join(' / ')}</p>}</div>)}</div></div>}</Card>)}
      </div>}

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

      {tab === 'prompts' && <div className="space-y-4"><Button variant="outline" onClick={() => projectId && runDownload(() => downloadPrompts(projectId))} disabled={busy}><Download />{t('Download prompts')}</Button>{can('agent:run') && workspace.scenes.some((scene) => scene.shots.length > 0) && <Button variant="secondary" onClick={runPromptGeneration} disabled={busy}><WandSparkles />{t('Generate Batch prompts')}</Button>}{workspace.generated_prompts.length === 0 ? <Card><CardContent className="py-16 text-center text-sm text-muted-foreground">{t('Generate a prompt from a shot. It will automatically become the immutable baseline for an annotation.')}</CardContent></Card> : workspace.generated_prompts.slice().reverse().map((prompt) => <Card key={prompt.prompt_id}><CardHeader><CardTitle>{t('Generated prompt')}</CardTitle><p className="text-xs text-muted-foreground">{new Date(prompt.generated_at).toLocaleString()} {prompt.annotation_id ? `· ${t('Linked to annotation')}` : ''}</p></CardHeader><CardContent><pre className="whitespace-pre-wrap font-sans text-sm leading-6">{prompt.content}</pre></CardContent></Card>)}</div>}
      {tab === 'vfx' && <div className="space-y-4">
        <Card><CardHeader><CardTitle>{t('VFX reference library')}</CardTitle><p className="text-xs text-muted-foreground">{t('Project-specific VFX references shared with the shot-design and prompt-generation agents.')}</p></CardHeader><CardContent className="space-y-4">
          {can('assets:write') && <form className="grid gap-4 md:grid-cols-[240px_1fr]" onSubmit={submitVfxReference}>
            <div className="space-y-3">
              <label className="relative grid h-36 cursor-pointer place-items-center overflow-hidden rounded-xl border border-dashed text-center text-xs text-muted-foreground transition-colors hover:bg-accent">
                {vfxFile ? <img src={URL.createObjectURL(vfxFile)} alt="" className="absolute inset-0 h-full w-full object-cover" /> : <span className="px-3">{t('Choose an image (PNG/JPG/WEBP)')}</span>}
                <input type="file" accept=".png,.jpg,.jpeg,.webp" className="hidden" onChange={(event) => setVfxFile(event.target.files?.[0] || null)} />
              </label>
              <Input required placeholder={t('Reference name')} value={vfxName} onChange={(event) => setVfxName(event.target.value)} />
              <Input placeholder={t('FX family tag, e.g. {FX:energy-burst}')} value={vfxFamily} onChange={(event) => setVfxFamily(event.target.value)} />
              <Input placeholder={t('Category')} value={vfxCategory} onChange={(event) => setVfxCategory(event.target.value)} />
            </div>
            <div className="flex flex-col gap-3">
              <Textarea required placeholder={t('Reusable visual properties: behavior, material, light, particles, scale...')} value={vfxDescription} onChange={(event) => setVfxDescription(event.target.value)} className="min-h-36 flex-1" />
              <Button disabled={busy || !vfxFile}><ImagePlus />{t('Add reference')}</Button>
            </div>
          </form>}
          {can('agent:run') && <label className="flex cursor-pointer flex-wrap items-center justify-between gap-3 rounded-xl border px-4 py-3 transition-colors hover:bg-accent"><span className="max-w-xl text-sm text-muted-foreground">{t('Import an external VFX knowledge base (.zip with index documents and images) — the Agent parses it into reviewable entries.')}</span><span className="flex items-center gap-2 text-sm font-medium text-primary"><Upload className="h-4 w-4" />{t('Import archive')}</span><input type="file" accept=".zip" className="hidden" onChange={runVfxImport} /></label>}
        </CardContent></Card>
        {vfxReferences.length === 0 ? <Card><CardContent className="py-16 text-center text-sm text-muted-foreground">{t('No VFX references yet.')}</CardContent></Card> : <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">{vfxReferences.map((reference) => <Card key={reference.reference_id} className="overflow-hidden"><CardContent className="p-4"><VfxReferenceThumb projectId={projectId || ''} reference={reference} /><div className="mt-3 flex items-start justify-between gap-2"><div className="min-w-0"><p className="truncate text-sm font-semibold">{reference.name}</p><p className="truncate text-xs text-muted-foreground">{reference.category}{reference.fx_family ? ` · ${reference.fx_family}` : ''} · {reference.source === 'import' ? t('Imported') : t('Manual')}</p></div>{can('assets:write') && <Button variant="ghost" size="icon" onClick={() => removeVfxReference(reference.reference_id)} disabled={busy} aria-label={t('Delete')}><Trash2 className="h-3.5 w-3.5" /></Button>}</div><p className="mt-2 whitespace-pre-wrap text-xs leading-5 text-muted-foreground">{reference.description}</p>{reference.exclude && <p className="mt-1 text-xs text-destructive">{t('Exclude')}: {reference.exclude}</p>}</CardContent></Card>)}</div>}
      </div>}
        {projectId && <VfxDraftsPanel projectId={projectId} canWrite={can('assets:write')} references={vfxReferences} onReferencesChanged={loadVfxReferences} onError={(message) => setError(message)} />}
      {editingScene && <SceneEditDialog scene={editingScene} busy={busy} onClose={() => setEditingScene(null)} onSave={saveSceneChanges} />}
      {scriptAgentOpen && <div className="fixed inset-0 z-50 grid place-items-center bg-black/50 p-4"><Card className="w-full max-w-2xl"><CardHeader><div className="flex items-center justify-between"><CardTitle>{t('Revise script with Agent')}</CardTitle><Button variant="ghost" size="icon" onClick={() => setScriptAgentOpen(false)}><X /></Button></div><p className="text-sm text-muted-foreground">{t('The Agent will create or update a draft version. You must review and save it manually unless YOLO mode is enabled.')}</p></CardHeader><CardContent className="space-y-3"><Textarea className="min-h-40" value={scriptAgentPrompt} onChange={(event) => setScriptAgentPrompt(event.target.value)} placeholder={t('Describe the script changes you want...')} /><div className="flex justify-end gap-2"><Button variant="outline" onClick={() => setScriptAgentOpen(false)}>{t('Cancel')}</Button><Button onClick={runScriptRevisionAgent} disabled={busy || !scriptAgentPrompt.trim()}><Bot />{t('Create Agent revision')}</Button></div></CardContent></Card></div>}
      {manualScene && <div className="fixed inset-0 z-50 grid place-items-center bg-black/50 p-4"><Card className="w-full max-w-2xl"><CardHeader><div className="flex items-center justify-between"><CardTitle>{t('Refine scene {number} with Agent', { number: manualScene.scene_number })}</CardTitle><Button variant="ghost" size="icon" onClick={() => setManualScene(null)}><X /></Button></div><p className="text-sm text-muted-foreground">{t('The Agent can read the full script and this scene analysis. Source names, dialogue, and source wording remain protected.')}</p></CardHeader><CardContent className="space-y-3"><Textarea className="min-h-36" value={manualPrompt} onChange={(event) => setManualPrompt(event.target.value)} placeholder={t('Tell the Agent what should be improved...')} /><div className="flex justify-end gap-2"><Button variant="outline" onClick={() => setManualScene(null)}>{t('Cancel')}</Button><Button onClick={startManualSceneConversation} disabled={busy || !manualPrompt.trim()}><Bot />{t('Create Agent conversation')}</Button></div></CardContent></Card></div>}
      {comparisonOpen && comparison && <ScriptComparisonDialog comparison={comparison} onClose={() => setComparisonOpen(false)} />}
      {comparisonLoading && <div className="fixed inset-0 z-[60] grid place-items-center bg-black/35" role="status" aria-live="polite"><div className="flex items-center gap-3 rounded-xl border bg-background px-5 py-4 shadow-xl"><Loader2 className="h-5 w-5 animate-spin text-primary" /><span className="text-sm font-medium">{t('Comparing')}…</span></div></div>}
      {outputOpen && activeAgentRun && <AgentOutputDialog run={activeAgentRun} busy={busy} canApply={activeAgentRun.run_type === 'script_revision_edit' ? false : activeAgentRun.run_type === 'prompt_generation' ? can('prompts:write') : activeAgentRun.run_type === 'vfx_import' ? can('assets:write') : can('script:write')} onApply={applyActiveAgentRun} onMessage={continueActiveConversation} onClose={() => setOutputOpen(false)} />}
    </div>
  )
}

function changedTextParts(before: string, after: string) {
  let start = 0
  while (start < before.length && start < after.length && before[start] === after[start]) start += 1
  let beforeEnd = before.length
  let afterEnd = after.length
  while (beforeEnd > start && afterEnd > start && before[beforeEnd - 1] === after[afterEnd - 1]) { beforeEnd -= 1; afterEnd -= 1 }
  return { start: after.slice(0, start), changed: after.slice(start, afterEnd), end: after.slice(afterEnd) }
}

function InlineDiffEditor({ before, value, onChange, placeholder }: { before: string; value: string; onChange: (value: string) => void; placeholder: string }) {
  const highlightRef = useRef<HTMLPreElement>(null)
  const parts = changedTextParts(before, value)
  return <div className="relative min-h-[360px] overflow-hidden rounded-xl border border-input bg-background shadow-sm focus-within:ring-2 focus-within:ring-ring">
    <pre ref={highlightRef} aria-hidden="true" className="pointer-events-none absolute inset-0 overflow-hidden whitespace-pre-wrap break-words px-4 py-3 font-sans text-sm leading-6 text-foreground">{parts.start}<mark className="rounded bg-primary/25 text-foreground">{parts.changed}</mark>{parts.end}{value.endsWith('\n') ? '\n' : ''}</pre>
    <textarea className="relative z-10 min-h-[360px] w-full resize-y overflow-auto bg-transparent px-4 py-3 font-sans text-sm leading-6 text-transparent caret-foreground outline-none selection:bg-primary/25" value={value} placeholder={placeholder} spellCheck={false} onChange={(event) => onChange(event.target.value)} onScroll={(event) => { if (highlightRef.current) { highlightRef.current.scrollTop = event.currentTarget.scrollTop; highlightRef.current.scrollLeft = event.currentTarget.scrollLeft } }} />
  </div>
}

function ScriptComparisonDialog({ comparison, onClose }: { comparison: ScriptVersionComparison; onClose: () => void }) {
  const { t } = useLanguage()
  const leftRef = useRef<HTMLPreElement>(null)
  const rightRef = useRef<HTMLPreElement>(null)
  const syncing = useRef(false)
  const syncScroll = (source: HTMLPreElement, target: HTMLPreElement | null) => {
    if (!target || syncing.current) return
    syncing.current = true
    const verticalRange = Math.max(1, source.scrollHeight - source.clientHeight)
    const horizontalRange = Math.max(1, source.scrollWidth - source.clientWidth)
    target.scrollTop = (source.scrollTop / verticalRange) * Math.max(0, target.scrollHeight - target.clientHeight)
    target.scrollLeft = (source.scrollLeft / horizontalRange) * Math.max(0, target.scrollWidth - target.clientWidth)
    requestAnimationFrame(() => { syncing.current = false })
  }
  const render = (side: 'left' | 'right') => {
    const text = comparison[side].content
    const ranges = comparison.changes.map((change) => side === 'left' ? [change.left_start, change.left_end] : [change.right_start, change.right_end])
    const nodes: ReactNode[] = []; let cursor = 0
    ranges.forEach(([start, end], index) => { nodes.push(text.slice(cursor, start)); nodes.push(<mark className="bg-primary/25 text-foreground" key={index}>{text.slice(start, end) || '∅'}</mark>); cursor = end })
    nodes.push(text.slice(cursor)); return nodes
  }

  return <div className="fixed inset-0 z-50 bg-black/50 p-4" role="dialog" aria-modal="true"><div className="mx-auto flex h-full max-w-7xl flex-col rounded-xl border bg-background shadow-xl"><div className="flex items-center justify-between border-b p-4"><div><p className="font-semibold">{t('Script version comparison')}</p><p className="text-xs text-muted-foreground">v{comparison.left.revision_number} ↔ v{comparison.right.revision_number} · {t('Synchronized scrolling')}</p></div><Button size="icon" variant="ghost" onClick={onClose}><X /></Button></div><div className="grid min-h-0 flex-1 md:grid-cols-2"><pre ref={leftRef} onScroll={(event) => syncScroll(event.currentTarget, rightRef.current)} className="overflow-auto whitespace-pre-wrap border-r p-4 font-sans text-sm leading-6">{render('left')}</pre><pre ref={rightRef} onScroll={(event) => syncScroll(event.currentTarget, leftRef.current)} className="overflow-auto whitespace-pre-wrap p-4 font-sans text-sm leading-6">{render('right')}</pre></div></div></div>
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

function SceneField({ label, value }: { label: string; value?: string }) {
  if (!value) return null
  return <div><p className="text-xs font-medium text-muted-foreground">{label}</p><p className="mt-1 whitespace-pre-wrap">{value}</p></div>
}

function SceneEditDialog({ scene, busy, onClose, onSave }: { scene: Workspace['scenes'][number]; busy: boolean; onClose: () => void; onSave: (scene: Workspace['scenes'][number]) => Promise<void> }) {
  const { t } = useLanguage()
  const [draft, setDraft] = useState({ ...scene })
  const setText = (key: string, value: string) => setDraft((current) => ({ ...current, [key]: value }))
  const setList = (key: string, value: string) => setDraft((current) => ({ ...current, [key]: value.split(/[,，\n]/).map((item) => item.trim()).filter(Boolean) }))
  return <div className="fixed inset-0 z-50 grid place-items-center bg-black/50 p-4"><Card className="max-h-[90vh] w-full max-w-3xl overflow-auto"><CardHeader><div className="flex items-center justify-between"><CardTitle>{t('Edit scene {number} analysis', { number: scene.scene_number })}</CardTitle><Button variant="ghost" size="icon" onClick={onClose}><X /></Button></div><p className="text-sm text-muted-foreground">{t('Source title is protected')}: {scene.title}</p></CardHeader><CardContent className="grid gap-3 md:grid-cols-2"><label className="space-y-1 text-sm"><span>{t('Resolved scene title')}</span><Input value={draft.resolved_title || ''} onChange={(event) => setText('resolved_title', event.target.value)} /></label><label className="space-y-1 text-sm md:col-span-2"><span>{t('Summary')}</span><Textarea value={draft.summary || ''} onChange={(event) => setText('summary', event.target.value)} /></label>{(['narrative_goal', 'conflict', 'emotional_shift', 'continuity_notes'] as const).map((key) => <label className="space-y-1 text-sm" key={key}><span>{t(({ narrative_goal: 'Narrative goal', conflict: 'Conflict', emotional_shift: 'Emotional shift', continuity_notes: 'Continuity notes' })[key])}</span><Textarea value={draft[key] || ''} onChange={(event) => setText(key, event.target.value)} /></label>)}{(['characters', 'props', 'special_terms'] as const).map((key) => <label className="space-y-1 text-sm" key={key}><span>{t(({ characters: 'Characters', props: 'Props', special_terms: 'Special terms' })[key])}</span><Textarea value={(draft[key] || []).join('\n')} onChange={(event) => setList(key, event.target.value)} /></label>)}<div className="flex justify-end gap-2 md:col-span-2"><Button variant="outline" onClick={onClose}>{t('Cancel')}</Button><Button onClick={() => onSave(draft)} disabled={busy}>{t('Save changes')}</Button></div></CardContent></Card></div>
}

function AgentOutputDialog({ run, busy, canApply, onApply, onMessage, onClose }: { run: AgentRun; busy: boolean; canApply: boolean; onApply: () => Promise<void>; onMessage: (prompt: string) => Promise<void>; onClose: () => void }) {
  const { t } = useLanguage()
  const [message, setMessage] = useState('')
  const output = run.output?.map((item) => item.content).join('') || t('Waiting for AI output...')
  const title = run.run_type === 'script_revision_edit' ? t('Agent script-revision conversation') : run.run_type === 'vfx_import' ? t('Agent VFX-import draft') : run.run_type === 'shot_design' ? t('Agent shot-design draft') : run.run_type === 'prompt_generation' ? t('Agent prompt-generation draft') : run.run_type === 'semantic_breakdown' ? t('Agent semantic-breakdown draft') : t('Agent scene-analysis draft')
  const hint = run.run_type === 'vfx_import' ? t('Review the proposed reference entries before applying.') : run.run_type === 'shot_design' ? t('Review the shot plan and Batch grouping before applying.') : run.run_type === 'prompt_generation' ? t('Review the Batch prompts before applying.') : t('Review scenes, knowledge, and entity mappings before applying.')
  let resultView: ReactNode = null
  if (run.result) {
    if (run.run_type === 'shot_design') {
      const shots = run.result.shots ?? []
      const batches = run.result.batches ?? []
      resultView = <div className="mt-3 space-y-3"><div className="flex flex-wrap gap-2"><Badge variant="secondary">{t('{count} shots', { count: shots.length })}</Badge><Badge variant="secondary">{t('{count} batches', { count: batches.length })}</Badge></div>{shots.map((shot) => <div className="rounded-xl border p-3" key={`${shot.source_scene_number}-${shot.order}`}><div className="flex flex-wrap items-center gap-2"><Badge variant="secondary">S{shot.source_scene_number} ? #{shot.order}</Badge><span className="text-sm font-medium">{shot.task}</span><span className="text-xs text-muted-foreground">{shot.shot_size} ? {shot.camera_movement} ? {shot.duration_seconds}s</span></div><p className="mt-2 text-sm text-muted-foreground">{shot.description}</p></div>)}</div>
    } else if (run.run_type === 'prompt_generation') {
      const prompts = run.result.batch_prompts ?? []
      resultView = <div className="mt-3 space-y-3"><div className="flex flex-wrap gap-2"><Badge variant="secondary">{t('{count} Batch prompts', { count: prompts.length })}</Badge></div>{prompts.map((item) => <div className="rounded-xl border p-3" key={`${item.source_scene_number}-${item.batch_index}`}><div className="flex flex-wrap items-center gap-2"><Badge variant="secondary">{t('Episode {episode}', { episode: item.episode })} ? Batch {item.batch_index}</Badge><span className="text-xs text-muted-foreground">{item.estimated_seconds}s ? {t('Shots')}: {item.shot_orders.join(', ')}</span></div><pre className="mt-2 whitespace-pre-wrap font-sans text-sm leading-6 text-muted-foreground">{item.content}</pre></div>)}</div>
    } else if (run.run_type === 'vfx_import') {
      const entries = run.result.entries ?? []
      resultView = <div className="mt-3 space-y-3"><div className="flex flex-wrap gap-2"><Badge variant="secondary">{t('{count} reference entries', { count: entries.length })}</Badge></div>{entries.map((entry) => <div className="rounded-xl border p-3" key={entry.file}><div className="flex flex-wrap items-center gap-2"><Badge variant="secondary">{entry.category}</Badge><span className="text-sm font-medium">{entry.name}</span>{entry.fx_family && <span className="text-xs text-primary">{entry.fx_family}</span>}</div><p className="mt-1 break-all text-xs text-muted-foreground">{entry.file}</p><p className="mt-2 text-sm text-muted-foreground">{entry.description}</p>{entry.exclude && <p className="mt-1 text-xs text-destructive">{t('Exclude')}: {entry.exclude}</p>}</div>)}</div>
    } else {
      const scenes = run.result.scenes ?? []
      const knowledge = run.result.knowledge ?? []
      const proposals = run.result.entity_mapping_proposals ?? []
      resultView = <div className="mt-3 space-y-3"><div className="flex flex-wrap gap-2"><Badge variant="secondary">{t('{count} scene drafts', { count: scenes.length })}</Badge><Badge variant="secondary">{t('{count} knowledge drafts', { count: knowledge.length })}</Badge><Badge variant="secondary">{t('{count} mapping proposals', { count: proposals.length })}</Badge></div>{scenes.map((scene) => <div className="rounded-xl border p-3" key={scene.source_scene_number}><p className="font-medium">{t('Scene {number}: {title}', { number: scene.source_scene_number, title: scene.title })}</p>{scene.resolved_scene_title !== scene.title && <p className="text-xs text-primary">{t('Resolved scene title')}: {scene.resolved_scene_title}</p>}<p className="mt-2 text-sm text-muted-foreground">{scene.summary}</p></div>)}</div>
    }
  }
  return <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4" role="dialog" aria-modal="true"><div className="flex h-[min(90vh,820px)] w-full max-w-5xl flex-col border bg-background shadow-xl"><div className="flex items-center justify-between border-b px-4 py-3"><div className="flex items-center gap-2"><Monitor className="h-4 w-4" /><div><p className="font-semibold">{title}</p><p className="text-xs text-muted-foreground">{run.model} ? {t(run.status)}</p></div></div><Button variant="ghost" size="icon" onClick={onClose} aria-label={t('Close')}><X /></Button></div><div className="grid min-h-0 flex-1 md:grid-cols-[1fr_1fr]"><pre className="min-h-48 overflow-auto bg-zinc-950 p-4 font-mono text-xs leading-5 text-zinc-100 whitespace-pre-wrap">{output}</pre><div className="overflow-auto p-4"><p className="text-sm font-medium">{hint}</p>{run.result ? resultView : <p className="mt-4 text-sm text-muted-foreground">{t('The structured draft will appear when the Agent finishes.')}</p>}</div></div>{(run.run_type === 'manual_scene_refinement' || run.run_type === 'script_revision_edit') && <div className="flex gap-2 border-t p-3"><Textarea className="min-h-10 flex-1" value={message} onChange={(event) => setMessage(event.target.value)} placeholder={t(run.run_type === 'script_revision_edit' ? 'Continue revising the script...' : 'Continue refining this scene...')} disabled={run.status === 'running'} /><Button onClick={async () => { await onMessage(message); setMessage('') }} disabled={busy || run.status === 'running' || !message.trim()}>{t('Send')}</Button></div>}{run.error && <div className="border-t border-destructive/30 bg-destructive/10 p-3 text-sm text-destructive">{run.error}</div>}<div className="flex justify-end gap-2 border-t p-3">{run.applied_at ? <Badge>{t('Applied')}</Badge> : run.status === 'completed' && run.result && canApply && <Button onClick={onApply} disabled={busy}>{t('Apply draft to project')}</Button>}<Button variant="outline" onClick={onClose}>{t('Close')}</Button></div></div></div>
}

function VfxReferenceThumb({ projectId, reference }: { projectId: string; reference: VfxReference }) {
  const [url, setUrl] = useState<string | null>(null)
  useEffect(() => {
    let active = true
    let objectUrl = ''
    const token = localStorage.getItem('token')
    fetch(vfxReferenceFileUrl(projectId, reference.reference_id), { headers: token ? { Authorization: `Bearer ${token}` } : {} })
      .then((response) => (response.ok ? response.blob() : Promise.reject(new Error('fetch failed'))))
      .then((blob) => { if (active) { objectUrl = URL.createObjectURL(blob); setUrl(objectUrl) } })
      .catch(() => undefined)
    return () => { active = false; if (objectUrl) URL.revokeObjectURL(objectUrl) }
  }, [projectId, reference.reference_id])
  return url
    ? <img src={url} alt={reference.name} className="h-36 w-full rounded-xl object-cover" />
    : <div className="grid h-36 w-full place-items-center rounded-xl bg-muted px-3 text-center text-xs text-muted-foreground">{reference.filename}</div>
}
