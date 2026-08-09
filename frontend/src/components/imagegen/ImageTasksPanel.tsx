import { useCallback, useEffect, useState } from 'react'
import { Download, ImageIcon, Loader2 } from 'lucide-react'
import { Badge } from '@/components/ui/Badge'
import { Button } from '@/components/ui/Button'
import { fetchImageTaskAsset, getImageTask, listImageTasks, type ImageTask } from '@/api/imageTasks'
import { useLanguage } from '@/i18n/LanguageProvider'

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
  const [tasks, setTasks] = useState<ImageTask[]>([])
  const [loadError, setLoadError] = useState('')
  const load = useCallback(async () => {
    const recentIds = JSON.parse(sessionStorage.getItem('submitted-image-task-ids') || '[]') as string[]
    try {
      const listed = await listImageTasks()
      const known = new Set(listed.map((task) => task.task_id))
      const recovered = await Promise.all(recentIds.filter((id) => !known.has(id)).map((id) => getImageTask(id).catch(() => null)))
      setTasks([...listed, ...recovered.filter((task): task is ImageTask => Boolean(task))].sort((a, b) => b.created_at.localeCompare(a.created_at)))
      setLoadError('')
    } catch (error: any) {
      const recovered = await Promise.all(recentIds.map((id) => getImageTask(id).catch(() => null)))
      setTasks(recovered.filter((task): task is ImageTask => Boolean(task)))
      setLoadError(error.response?.data?.detail || error.message || t('Unable to load image tasks'))
    }
  }, [t])
  useEffect(() => { load(); const timer = window.setInterval(load, 4000); return () => window.clearInterval(timer) }, [load])
  return <div className="space-y-4">
    <div><h2 className="text-xl font-semibold">{t('Image Generation Tasks')}</h2><p className="text-sm text-muted-foreground">{t('Your latest 25 image-generation tasks are retained.')}</p></div>
    {loadError && <div className="rounded-xl border border-destructive/30 bg-destructive/10 p-3 text-sm text-destructive">{loadError}</div>}
    {tasks.length === 0 ? <div className="rounded-2xl border border-dashed p-10 text-center text-muted-foreground">{t('No image-generation tasks yet.')}</div> : tasks.map((task) => <article key={task.task_id} className="space-y-4 rounded-2xl border bg-card p-4 shadow-sm">
      <div className="flex flex-wrap items-start gap-2"><ImageIcon className="mt-0.5 h-5 w-5 text-primary" /><div className="min-w-0 flex-1"><p className="break-words text-sm font-medium">{task.prompt}</p><p className="mt-1 break-all font-mono text-xs text-primary">{t('Task ID')}: {task.task_id}</p><p className="mt-1 text-xs text-muted-foreground">{new Date(task.created_at).toLocaleString()} · {task.source}</p>{task.submitted_by && <p className="text-xs text-muted-foreground">{t('Submitted by')}: {task.submitted_by.nickname || task.submitted_by.email} ({task.submitted_by.email})</p>}</div><Badge variant={task.status === 'failed' ? 'destructive' : 'secondary'}>{t(task.status)}</Badge></div>
      <div className="space-y-1"><div className="flex justify-between text-xs"><span>{t('Progress')}</span><span>{task.progress}%</span></div><div className="h-2 overflow-hidden rounded-full bg-muted"><div className="h-full bg-primary transition-all" style={{ width: `${task.progress}%` }} /></div></div>
      {task.error && <p className="rounded-lg bg-destructive/10 p-2 text-xs text-destructive">{task.error}</p>}
      <details className="rounded-xl border p-3"><summary className="cursor-pointer text-sm font-medium">{t('Generation Settings')}</summary><pre className="mt-3 overflow-x-auto whitespace-pre-wrap text-xs text-muted-foreground">{JSON.stringify(task.settings, null, 2)}</pre></details>
      {task.references.length > 0 && <div><p className="mb-2 text-sm font-medium">{t('Reference Images')}</p><div className="grid grid-cols-2 gap-3 sm:grid-cols-4">{task.references.map((item, index) => <TaskImage key={index} task={task} kind="reference" index={index} name={item.name} />)}</div></div>}
      {task.outputs.length > 0 && <div><p className="mb-2 text-sm font-medium">{t('Output Images')}</p><div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">{task.outputs.map((item, index) => <TaskImage key={index} task={task} kind="output" index={index} name={item.name} />)}</div></div>}
    </article>)}
  </div>
}
