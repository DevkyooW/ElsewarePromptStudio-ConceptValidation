import { ChangeEvent, FormEvent, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft, Bot, BookOpen, FileText, FolderOpen, ImagePlus, Sparkles, WandSparkles } from 'lucide-react'
import { Button } from '@/components/ui/Button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/Card'
import { Input } from '@/components/ui/Input'
import { Textarea } from '@/components/ui/Textarea'
import {
  addKnowledge,
  analyzeScript,
  generatePrompt,
  getWorkspace,
  listAgentEngines,
  runScriptAnalysisAgent,
  saveScript,
  uploadAsset,
  type Workspace,
  type ProjectCapability,
  type AgentEngine,
} from '@/api/projects'
import { useAppStore } from '@/stores/appStore'

type Tab = 'script' | 'breakdown' | 'knowledge' | 'assets' | 'prompts'

const tabs: Array<{ id: Tab; label: string; icon: typeof FileText }> = [
  { id: 'script', label: 'Script', icon: FileText },
  { id: 'breakdown', label: 'Breakdown', icon: WandSparkles },
  { id: 'knowledge', label: 'Knowledge', icon: BookOpen },
  { id: 'assets', label: 'Assets', icon: FolderOpen },
  { id: 'prompts', label: 'Generated prompts', icon: Sparkles },
]

export function ProjectWorkspacePage() {
  const { projectId } = useParams()
  const { setCurrentProject } = useAppStore()
  const [workspace, setWorkspace] = useState<Workspace | null>(null)
  const [capabilities, setCapabilities] = useState<ProjectCapability[]>([])
  const [tab, setTab] = useState<Tab>('script')
  const [title, setTitle] = useState('')
  const [script, setScript] = useState('')
  const [knowledgeTitle, setKnowledgeTitle] = useState('')
  const [knowledgeContent, setKnowledgeContent] = useState('')
  const [knowledgeTags, setKnowledgeTags] = useState('')
  const [agentEngine, setAgentEngine] = useState('native')
  const [agentEngines, setAgentEngines] = useState<AgentEngine[]>([])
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
      setError(err.response?.data?.detail || 'Unable to load project workspace')
    }
  }

  useEffect(() => { load() }, [projectId])

  async function saveCurrentScript() {
    if (!projectId || !script.trim()) return
    setBusy(true); setError(null)
    try { setWorkspace(await saveScript(projectId, title, script)) }
    catch (err: any) { setError(err.response?.data?.detail || 'Unable to save script') }
    finally { setBusy(false) }
  }

  async function runBreakdown() {
    if (!projectId) return
    setBusy(true); setError(null)
    try {
      await saveScript(projectId, title, script)
      setWorkspace(await analyzeScript(projectId))
      setTab('breakdown')
    } catch (err: any) { setError(err.response?.data?.detail || 'Unable to analyze script') }
    finally { setBusy(false) }
  }

  async function createKnowledge(event: FormEvent) {
    event.preventDefault()
    if (!projectId) return
    setBusy(true); setError(null)
    try {
      await addKnowledge(projectId, knowledgeTitle, knowledgeContent, knowledgeTags.split(','))
      setKnowledgeTitle(''); setKnowledgeContent(''); setKnowledgeTags('')
      await load()
    } catch (err: any) { setError(err.response?.data?.detail || 'Unable to save knowledge') }
    finally { setBusy(false) }
  }

  async function addAsset(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0]
    if (!projectId || !file) return
    setBusy(true); setError(null)
    try { await uploadAsset(projectId, file); await load() }
    catch (err: any) { setError(err.response?.data?.detail || 'Unable to upload asset') }
    finally { setBusy(false); event.target.value = '' }
  }

  async function createPrompt(sceneId: string, shotId?: string) {
    if (!projectId) return
    setBusy(true); setError(null)
    try { await generatePrompt(projectId, sceneId, shotId); await load(); setTab('prompts') }
    catch (err: any) { setError(err.response?.data?.detail || 'Unable to generate prompt') }
    finally { setBusy(false) }
  }

  async function runAgentAnalysis() {
    if (!projectId) return
    setBusy(true); setError(null)
    try { await runScriptAnalysisAgent(projectId, agentEngine); await load() }
    catch (err: any) { setError(err.response?.data?.detail || 'Unable to run script analysis agent') }
    finally { setBusy(false) }
  }

  const can = (capability: ProjectCapability) => capabilities.includes(capability)

  if (!workspace) return <div className="py-16 text-center text-sm text-muted-foreground">Loading project workspace...</div>

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center gap-3">
        <Link to="/projects"><Button variant="ghost" size="icon" aria-label="Back to projects"><ArrowLeft /></Button></Link>
        <div className="min-w-0 flex-1"><h1 className="text-2xl font-bold">Project workspace</h1><p className="text-sm text-muted-foreground">Build source material, generate prompts, then assess the generated baseline.</p></div>
        <Link to="/annotations"><Button variant="outline"><FileText />Open annotations</Button></Link>
      </div>

      {error && <div className="rounded-xl border border-destructive/30 bg-destructive/10 p-3 text-sm text-destructive">{error}</div>}

      <div className="flex flex-wrap gap-2 border-b pb-3">
        {tabs.map(({ id, label, icon: Icon }) => <Button key={id} variant={tab === id ? 'default' : 'ghost'} size="sm" onClick={() => setTab(id)}><Icon />{label}</Button>)}
      </div>

      {tab === 'script' && <Card><CardHeader><CardTitle>Script source</CardTitle></CardHeader><CardContent className="space-y-4">
        <Input placeholder="Script title" value={title} onChange={(e) => setTitle(e.target.value)} disabled={!can('script:write')} />
        <Textarea className="min-h-[360px]" placeholder="Paste or write the script. Separate scenes with blank lines." value={script} onChange={(e) => setScript(e.target.value)} disabled={!can('script:write')} />
        <div className="flex flex-wrap gap-3">{can('script:write') && <Button onClick={saveCurrentScript} disabled={busy || !script.trim()}>Save script</Button>}{can('script:write') && <Button variant="outline" onClick={runBreakdown} disabled={busy || !script.trim()}><WandSparkles />Analyze and break down</Button>}{can('agent:run') && agentEngines.length > 0 && <><select className="h-9 rounded-full border bg-background px-3 text-sm" value={agentEngine} onChange={(event) => setAgentEngine(event.target.value)}>{agentEngines.map((engine) => <option key={engine.id} value={engine.id}>{engine.label}</option>)}</select><Button variant="secondary" onClick={runAgentAnalysis} disabled={busy || !script.trim()}><Bot />AI script analysis</Button></>}</div>
      </CardContent></Card>}

      {tab === 'breakdown' && <div className="space-y-4">{workspace.scenes.length === 0 ? <Card><CardContent className="py-16 text-center text-sm text-muted-foreground">Save a script and run analysis to create scene and shot breakdowns.</CardContent></Card> : workspace.scenes.map((scene) => <Card key={scene.scene_id}><CardHeader><CardTitle>Scene {scene.scene_number}: {scene.title}</CardTitle><p className="text-sm text-muted-foreground">{scene.summary}</p></CardHeader><CardContent className="space-y-3">{scene.shots.map((shot) => <div key={shot.shot_id} className="flex flex-col gap-3 border-t pt-3 md:flex-row md:items-center"><div className="min-w-0 flex-1"><p className="font-medium">Shot {shot.order} · {shot.camera}</p><p className="text-sm text-muted-foreground">{shot.description}</p></div>{can('prompts:write') && <Button size="sm" onClick={() => createPrompt(scene.scene_id, shot.shot_id)} disabled={busy}><Sparkles />Generate prompt</Button>}</div>)}</CardContent></Card>)}</div>}

      {tab === 'knowledge' && <div className="grid gap-6 lg:grid-cols-[360px_1fr]"><Card><CardHeader><CardTitle>New knowledge entry</CardTitle></CardHeader><CardContent><form className="space-y-3" onSubmit={createKnowledge}><Input required placeholder="Title" value={knowledgeTitle} onChange={(e) => setKnowledgeTitle(e.target.value)} /><Textarea required placeholder="Characters, world setting, visual style, rules..." value={knowledgeContent} onChange={(e) => setKnowledgeContent(e.target.value)} /><Input placeholder="Tags, separated by commas" value={knowledgeTags} onChange={(e) => setKnowledgeTags(e.target.value)} /><Button className="w-full" disabled={busy}>Add entry</Button></form></CardContent></Card><div className="space-y-3">{workspace.knowledge.length === 0 ? <Card><CardContent className="py-12 text-center text-sm text-muted-foreground">No knowledge entries yet.</CardContent></Card> : workspace.knowledge.map((item) => <Card key={item.knowledge_id}><CardContent className="p-5"><p className="font-semibold">{item.title}</p><p className="mt-2 whitespace-pre-wrap text-sm text-muted-foreground">{item.content}</p><p className="mt-3 text-xs text-muted-foreground">{item.tags.join(' · ')}</p></CardContent></Card>)}</div></div>}

      {tab === 'assets' && <div className="space-y-4"><Card><CardHeader><CardTitle>Reference assets</CardTitle></CardHeader><CardContent><label className="flex cursor-pointer items-center justify-center gap-2 rounded-xl border border-dashed p-8 text-sm text-muted-foreground hover:bg-accent"><ImagePlus />Upload image, audio, or video<Input className="hidden" type="file" accept="image/*,audio/*,video/*" onChange={addAsset} /></label></CardContent></Card><div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{workspace.assets.map((asset) => <Card key={asset.asset_id}><CardContent className="p-4"><p className="truncate font-medium">{asset.filename}</p><p className="mt-1 text-xs text-muted-foreground">{asset.media_type} · {(asset.size_bytes / 1024 / 1024).toFixed(2)} MB</p></CardContent></Card>)}</div></div>}

      {tab === 'prompts' && <div className="space-y-4">{workspace.generated_prompts.length === 0 ? <Card><CardContent className="py-16 text-center text-sm text-muted-foreground">Generate a prompt from a shot. It will automatically become the immutable baseline for an annotation.</CardContent></Card> : workspace.generated_prompts.slice().reverse().map((prompt) => <Card key={prompt.prompt_id}><CardHeader><CardTitle>Generated prompt</CardTitle><p className="text-xs text-muted-foreground">{new Date(prompt.generated_at).toLocaleString()} {prompt.annotation_id ? '· Linked to annotation' : ''}</p></CardHeader><CardContent><pre className="whitespace-pre-wrap font-sans text-sm leading-6">{prompt.content}</pre></CardContent></Card>)}</div>}
    </div>
  )
}
