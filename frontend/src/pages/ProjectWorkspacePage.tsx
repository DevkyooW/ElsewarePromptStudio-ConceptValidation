import { ChangeEvent, FormEvent, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft, Bot, BookOpen, Download, FileText, FolderOpen, ImagePlus, Sparkles, Upload, WandSparkles } from 'lucide-react'
import { Button } from '@/components/ui/Button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/Card'
import { Input } from '@/components/ui/Input'
import { Textarea } from '@/components/ui/Textarea'
import {
  addKnowledge,
  analyzeScript,
  downloadAsset,
  downloadAssets,
  downloadKnowledge,
  downloadProject,
  downloadPrompts,
  downloadScript,
  generatePrompt,
  getWorkspace,
  importScript,
  listAgentEngines,
  runScriptAnalysisAgent,
  saveScript,
  uploadAsset,
  type Workspace,
  type ProjectCapability,
  type AgentEngine,
} from '@/api/projects'
import { useAppStore } from '@/stores/appStore'
import { useLanguage } from '@/i18n/LanguageProvider'

type Tab = 'script' | 'breakdown' | 'knowledge' | 'assets' | 'prompts'

const tabs: Array<{ id: Tab; label: string; icon: typeof FileText }> = [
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
  const [capabilities, setCapabilities] = useState<ProjectCapability[]>([])
  const [tab, setTab] = useState<Tab>('script')
  const [title, setTitle] = useState('')
  const [script, setScript] = useState('')
  const [knowledgeTitle, setKnowledgeTitle] = useState('')
  const [knowledgeContent, setKnowledgeContent] = useState('')
  const [knowledgeKind, setKnowledgeKind] = useState('general')
  const [knowledgeTags, setKnowledgeTags] = useState('')
  const [knowledgeAssetIds, setKnowledgeAssetIds] = useState<string[]>([])
  const [agentEngine, setAgentEngine] = useState('native')
  const [agentEngines, setAgentEngines] = useState<AgentEngine[]>([])
  const [selectedAssets, setSelectedAssets] = useState<string[]>([])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function load() {
    if (!projectId) return
    try {
      const response = await getWorkspace(projectId)
      const next = response.workspace
      setWorkspace(next)
      setCapabilities(response.capabilities)
      setTitle(next.script.title)
      setScript(next.script.content)
      setCurrentProject(projectId)
      const engines = await listAgentEngines(projectId)
      setAgentEngines(engines)
      if (!engines.some((engine) => engine.id === agentEngine)) setAgentEngine(engines[0]?.id || 'native')
    } catch (err: any) {
      setError(err.response?.data?.detail || t('Unable to load project workspace'))
    }
  }

  useEffect(() => { load() }, [projectId])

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
      setWorkspace(await analyzeScript(projectId))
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
    try { await uploadAsset(projectId, file); await load() }
    catch (err: any) { setError(err.response?.data?.detail || t('Unable to upload asset')) }
    finally { setBusy(false); event.target.value = '' }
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
    try { await generatePrompt(projectId, sceneId, shotId); await load(); setTab('prompts') }
    catch (err: any) { setError(err.response?.data?.detail || t('Unable to generate prompt')) }
    finally { setBusy(false) }
  }

  async function runAgentAnalysis() {
    if (!projectId) return
    setBusy(true); setError(null)
    try { await runScriptAnalysisAgent(projectId, agentEngine); await load() }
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
        <div className="flex gap-2"><Button variant="outline" onClick={() => projectId && runDownload(() => downloadProject(projectId))} disabled={busy}><Download />{t('Download project')}</Button><Link to="/annotations"><Button variant="outline"><FileText />{t('Open annotations')}</Button></Link></div>
      </div>

      {error && <div className="rounded-xl border border-destructive/30 bg-destructive/10 p-3 text-sm text-destructive">{error}</div>}

      <div className="flex flex-wrap gap-2 border-b pb-3">
        {tabs.map(({ id, label, icon: Icon }) => <Button key={id} variant={tab === id ? 'default' : 'ghost'} size="sm" onClick={() => setTab(id)}><Icon />{t(label)}</Button>)}
      </div>

      {tab === 'script' && <Card><CardHeader><CardTitle>{t('Script source')}</CardTitle></CardHeader><CardContent className="space-y-4">
        <Input placeholder={t('Script title')} value={title} onChange={(e) => setTitle(e.target.value)} disabled={!can('script:write')} />
        <Textarea className="min-h-[360px]" placeholder={t('Paste or write the script. Separate scenes with blank lines.')} value={script} onChange={(e) => setScript(e.target.value)} disabled={!can('script:write')} />
        <div className="flex flex-wrap gap-3">{can('script:write') && <label className="inline-flex h-10 cursor-pointer items-center gap-2 rounded-xl border px-3 text-sm font-medium"><Upload className="h-4 w-4" />{t('Import script')}<Input className="hidden" type="file" accept=".pdf,.txt,.doc,.docx,.md,.markdown" onChange={importScriptFile} /></label>}{can('script:read') && <Button variant="outline" onClick={() => projectId && runDownload(() => downloadScript(projectId))} disabled={busy}><Download />{t('Download script')}</Button>}{can('script:write') && <Button onClick={saveCurrentScript} disabled={busy || !script.trim()}>{t('Save script')}</Button>}{can('script:write') && <Button variant="outline" onClick={runBreakdown} disabled={busy || !script.trim()}><WandSparkles />{t('Analyze and break down')}</Button>}{can('agent:run') && agentEngines.length > 0 && <><select className="h-9 rounded-full border bg-background px-3 text-sm" value={agentEngine} onChange={(event) => setAgentEngine(event.target.value)}>{agentEngines.map((engine) => <option key={engine.id} value={engine.id}>{t(engine.label)}</option>)}</select><Button variant="secondary" onClick={runAgentAnalysis} disabled={busy || !script.trim()}><Bot />{t('AI script analysis')}</Button></>}</div>
      </CardContent></Card>}

      {tab === 'breakdown' && <div className="space-y-4">{workspace.scenes.length === 0 ? <Card><CardContent className="py-16 text-center text-sm text-muted-foreground">{t('Save a script and run analysis to create scene and shot breakdowns.')}</CardContent></Card> : workspace.scenes.map((scene) => <Card key={scene.scene_id}><CardHeader><CardTitle>{t('Scene {number}: {title}', { number: scene.scene_number, title: scene.title })}</CardTitle><p className="text-sm text-muted-foreground">{scene.summary}</p></CardHeader><CardContent className="space-y-3">{scene.shots.map((shot) => <div key={shot.shot_id} className="flex flex-col gap-3 border-t pt-3 md:flex-row md:items-center"><div className="min-w-0 flex-1"><p className="font-medium">{t('Shot {order} · {camera}', { order: shot.order, camera: shot.camera })}</p><p className="text-sm text-muted-foreground">{shot.description}</p></div>{can('prompts:write') && <Button size="sm" onClick={() => createPrompt(scene.scene_id, shot.shot_id)} disabled={busy}><Sparkles />{t('Generate prompt')}</Button>}</div>)}</CardContent></Card>)}</div>}

      {tab === 'knowledge' && <div className="grid gap-6 lg:grid-cols-[360px_1fr]"><Card><CardHeader><CardTitle>{t('New knowledge entry')}</CardTitle></CardHeader><CardContent><form className="space-y-3" onSubmit={createKnowledge}><Input required placeholder={t('Title')} value={knowledgeTitle} onChange={(e) => setKnowledgeTitle(e.target.value)} /><select className="h-10 w-full rounded-xl border bg-background px-3 text-sm" value={knowledgeKind} onChange={(event) => setKnowledgeKind(event.target.value)}>{['general', 'character', 'relationship', 'plot', 'asset', 'setting', 'style'].map((kind) => <option key={kind} value={kind}>{t(`Knowledge kind: ${kind}`)}</option>)}</select><Textarea required placeholder={t('Characters, world setting, visual style, rules...')} value={knowledgeContent} onChange={(e) => setKnowledgeContent(e.target.value)} /><Input placeholder={t('Tags, separated by commas')} value={knowledgeTags} onChange={(e) => setKnowledgeTags(e.target.value)} />{workspace.assets.length > 0 && <fieldset className="space-y-2"><legend className="text-sm font-medium">{t('Linked assets')}</legend>{workspace.assets.map((asset) => <label className="flex items-center gap-2 text-sm" key={asset.asset_id}><input type="checkbox" checked={knowledgeAssetIds.includes(asset.asset_id)} onChange={(event) => setKnowledgeAssetIds((current) => event.target.checked ? [...current, asset.asset_id] : current.filter((id) => id !== asset.asset_id))} />{asset.filename}</label>)}</fieldset>}<Button className="w-full" disabled={busy}>{t('Add entry')}</Button></form></CardContent></Card><div className="space-y-3"><Button variant="outline" onClick={() => projectId && runDownload(() => downloadKnowledge(projectId))} disabled={busy}><Download />{t('Download knowledge base')}</Button>{workspace.knowledge.length === 0 ? <Card><CardContent className="py-12 text-center text-sm text-muted-foreground">{t('No knowledge entries yet.')}</CardContent></Card> : workspace.knowledge.map((item) => <Card key={item.knowledge_id}><CardContent className="p-5"><div className="flex items-center justify-between gap-3"><p className="font-semibold">{item.title}</p><span className="text-xs text-muted-foreground">{t(`Knowledge kind: ${item.kind || 'general'}`)}</span></div><p className="mt-2 whitespace-pre-wrap text-sm text-muted-foreground">{item.content}</p><p className="mt-3 text-xs text-muted-foreground">{item.tags.join(' · ')}</p>{item.asset_ids.length > 0 && <p className="mt-1 text-xs text-primary">{t('Linked assets')}: {item.asset_ids.map((id) => workspace.assets.find((asset) => asset.asset_id === id)?.filename).filter(Boolean).join(' · ')}</p>}</CardContent></Card>)}</div></div>}

      {tab === 'assets' && <div className="space-y-4"><Card><CardHeader><CardTitle>{t('Reference assets')}</CardTitle></CardHeader><CardContent className="space-y-3"><label className="flex cursor-pointer items-center justify-center gap-2 rounded-xl border border-dashed p-8 text-sm text-muted-foreground hover:bg-accent"><ImagePlus />{t('Upload image, audio, or video')}<Input className="hidden" type="file" accept="image/*,audio/*,video/*" onChange={addAsset} /></label>{selectedAssets.length > 0 && <Button variant="outline" onClick={() => projectId && runDownload(() => downloadAssets(projectId, selectedAssets))} disabled={busy}><Download />{t('Download selected assets')} ({selectedAssets.length})</Button>}</CardContent></Card><div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{workspace.assets.map((asset) => <Card key={asset.asset_id}><CardContent className="p-4"><div className="flex items-start gap-2"><input type="checkbox" aria-label={t('Select asset')} checked={selectedAssets.includes(asset.asset_id)} onChange={(event) => setSelectedAssets((current) => event.target.checked ? [...current, asset.asset_id] : current.filter((id) => id !== asset.asset_id))} /><div className="min-w-0 flex-1"><p className="truncate font-medium">{asset.filename}</p><p className="mt-1 text-xs text-muted-foreground">{asset.media_type} · {(asset.size_bytes / 1024 / 1024).toFixed(2)} MB</p></div></div><Button className="mt-3 w-full" size="sm" variant="outline" onClick={() => projectId && runDownload(() => downloadAsset(projectId, asset.asset_id, asset.filename))} disabled={busy}><Download />{t('Download')}</Button></CardContent></Card>)}</div></div>}

      {tab === 'prompts' && <div className="space-y-4"><Button variant="outline" onClick={() => projectId && runDownload(() => downloadPrompts(projectId))} disabled={busy}><Download />{t('Download prompts')}</Button>{workspace.generated_prompts.length === 0 ? <Card><CardContent className="py-16 text-center text-sm text-muted-foreground">{t('Generate a prompt from a shot. It will automatically become the immutable baseline for an annotation.')}</CardContent></Card> : workspace.generated_prompts.slice().reverse().map((prompt) => <Card key={prompt.prompt_id}><CardHeader><CardTitle>{t('Generated prompt')}</CardTitle><p className="text-xs text-muted-foreground">{new Date(prompt.generated_at).toLocaleString()} {prompt.annotation_id ? `· ${t('Linked to annotation')}` : ''}</p></CardHeader><CardContent><pre className="whitespace-pre-wrap font-sans text-sm leading-6">{prompt.content}</pre></CardContent></Card>)}</div>}
    </div>
  )
}
