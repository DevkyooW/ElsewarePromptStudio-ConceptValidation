import { useEffect, useState } from 'react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/Card'
import { Badge } from '@/components/ui/Badge'
import { Button } from '@/components/ui/Button'
import { Input } from '@/components/ui/Input'
import { Tabs, TabsList, TabsTrigger } from '@/components/ui/Tabs'
import {
  listAnnotations,
  getQualityStatistics,
  exportAnnotations,
  type Annotation,
  type QualityStatistics,
} from '@/api/annotations'
import { useAnnotationStore } from '@/stores/annotationStore'
import { useAppStore } from '@/stores/appStore'
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from 'recharts'
import { Download, FileText, CheckCircle, Clock, Sparkles, BarChart3 } from 'lucide-react'
import { useLanguage } from '@/i18n/LanguageProvider'

export function AnnotationList() {
  const { t } = useLanguage()
  const {
    annotations,
    setAnnotations,
    statistics,
    setStatistics,
    filters,
    setFilters,
    isLoading,
    setLoading,
    selectedAnnotation,
    setSelectedAnnotation,
  } = useAnnotationStore()
  const { currentProject } = useAppStore()

  const projectId = currentProject || 'default-project'
  const [exportModalOpen, setExportModalOpen] = useState(false)

  useEffect(() => {
    loadData()
  }, [projectId, filters])

  async function loadData() {
    setLoading(true)
    try {
      const [annotationsResult, stats] = await Promise.all([
        listAnnotations(projectId, {
          episode: filters.episode || undefined,
          only_with_edits: filters.onlyWithEdits,
          only_with_comparisons: filters.onlyWithComparisons,
        }),
        getQualityStatistics(projectId),
      ])
      setAnnotations(annotationsResult.annotations)
      setStatistics(stats)
    } catch (err) {
      console.error('Failed to load annotations:', err)
    } finally {
      setLoading(false)
    }
  }

  async function handleExport(format: 'json' | 'jsonl' | 'markdown') {
    try {
      const result = await exportAnnotations({
        range_type: 'project',
        format,
        project_ids: [projectId],
        include_original: true,
        include_modified: true,
        include_comparison: true,
        include_statistics: true,
      })

      const blob = new Blob([result.data], { type: 'application/json' })
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = result.filename
      a.click()
      URL.revokeObjectURL(url)
    } catch (err) {
      console.error('Export failed:', err)
    }
  }

  return (
    <div className="space-y-8">
      {/* HERO STRIP */}
      <section className="relative overflow-hidden rounded-3xl border bg-card shadow-[var(--shadow-card)]">
        <div className="bg-brand-gradient px-8 py-10 md:px-12 md:py-12">
          <div className="flex flex-col items-start justify-between gap-6 md:flex-row md:items-center">
            <div className="max-w-xl">
              <div className="mb-3 inline-flex items-center gap-2 rounded-full border border-white/30 bg-white/15 px-3 py-1 text-xs font-medium banner-fg backdrop-blur">
                <Sparkles className="h-3 w-3" />
                <span>{t('Annotation workspace')}</span>
              </div>
              <h1 className="text-3xl font-bold tracking-tight banner-fg md:text-4xl">
                {t('Annotations')}
              </h1>
              <p className="mt-2 text-sm banner-fg-muted md:text-base">
                {t('Track prompt edits, run AI comparisons across 7 quality dimensions, and export curated data for fine-tuning.')}
              </p>
            </div>
            <Button
              size="lg"
              onClick={() => setExportModalOpen(true)}
              className="bg-white text-foreground hover:bg-white/90 hover:shadow-lg"
            >
              <Download className="h-4 w-4" />
              {t('Export data')}
            </Button>
          </div>
        </div>
      </section>

      {/* Filters */}
      <Card>
        <CardContent className="p-5">
          <div className="flex flex-wrap items-center gap-4">
            <div className="flex items-center gap-2">
              <label className="text-sm font-medium text-muted-foreground">{t('Episode')}</label>
              <Input
                type="number"
                placeholder={t('All')}
                className="h-9 w-28"
                value={filters.episode || ''}
                onChange={(e) =>
                  setFilters({ episode: e.target.value ? Number(e.target.value) : null })
                }
              />
            </div>
            <label className="flex cursor-pointer items-center gap-2 rounded-xl border bg-card px-3 py-1.5 text-sm transition-colors hover:bg-accent">
              <input
                type="checkbox"
                checked={filters.onlyWithEdits}
                onChange={(e) => setFilters({ onlyWithEdits: e.target.checked })}
                className="h-4 w-4 rounded"
              />
              <span>{t('With edits only')}</span>
            </label>
            <label className="flex cursor-pointer items-center gap-2 rounded-xl border bg-card px-3 py-1.5 text-sm transition-colors hover:bg-accent">
              <input
                type="checkbox"
                checked={filters.onlyWithComparisons}
                onChange={(e) => setFilters({ onlyWithComparisons: e.target.checked })}
                className="h-4 w-4 rounded"
              />
              <span>{t('With comparisons only')}</span>
            </label>
          </div>
        </CardContent>
      </Card>

      {/* Statistics */}
      {statistics && statistics.total_samples > 0 && (
        <Card interactive>
          <CardHeader>
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-3">
                <span className="grid h-9 w-9 place-items-center rounded-xl bg-primary/10 text-primary">
                  <BarChart3 className="h-4 w-4" />
                </span>
                <CardTitle>{t('Quality statistics')}</CardTitle>
              </div>
              <Badge variant="success">{statistics.total_samples} {t('samples')}</Badge>
            </div>
          </CardHeader>
          <CardContent>
            <div className="grid gap-8 md:grid-cols-2">
              <div>
                <div className="mb-4">
                  <div className="flex items-baseline gap-2">
                    <span className="text-5xl font-bold tracking-tight">
                      {statistics.average_score.toFixed(1)}
                    </span>
                    <span className="text-sm text-muted-foreground">/ 5.0</span>
                  </div>
                  <div className="mt-1 text-xs uppercase tracking-wider text-muted-foreground">
                    {t('Average quality score')}
                  </div>
                </div>
                <div className="h-56">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                      data={Object.entries(statistics.score_distribution).map(
                        ([k, v]) => ({ score: `★ ${k}`, count: v }),
                      )}
                    >
                      <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" />
                      <XAxis dataKey="score" stroke="hsl(var(--muted-foreground))" fontSize={12} />
                      <YAxis stroke="hsl(var(--muted-foreground))" fontSize={12} />
                      <Tooltip
                        contentStyle={{
                          background: 'hsl(var(--popover))',
                          border: '1px solid hsl(var(--border))',
                          borderRadius: 12,
                        }}
                      />
                      <Bar dataKey="count" fill="hsl(var(--primary))" radius={[8, 8, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
              <div>
                <h4 className="mb-3 text-sm font-semibold">{t('Common improvements')}</h4>
                {statistics.common_improvements.length > 0 ? (
                  <ul className="space-y-2">
                    {statistics.common_improvements.map((imp, i) => (
                      <li
                        key={i}
                        className="flex items-start gap-2 rounded-xl border bg-muted/30 px-3 py-2 text-sm"
                      >
                        <CheckCircle className="mt-0.5 h-4 w-4 flex-shrink-0 text-[hsl(var(--success))]" />
                        <span>{imp}</span>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-sm text-muted-foreground">
                    {t('No improvements recorded yet.')}
                  </p>
                )}
              </div>
            </div>
          </CardContent>
        </Card>
      )}

      {/* Annotations List */}
      <Card>
        <CardHeader>
          <div className="flex items-center justify-between">
            <CardTitle>
              {t('Batches')}{' '}
              <span className="text-muted-foreground">({annotations.length})</span>
            </CardTitle>
          </div>
        </CardHeader>
        <CardContent>
          {isLoading ? (
            <div className="flex items-center justify-center py-16">
              <div className="h-8 w-8 animate-spin rounded-full border-4 border-primary border-t-transparent" />
            </div>
          ) : annotations.length === 0 ? (
            <div className="rounded-2xl border border-dashed bg-muted/20 py-16 text-center">
              <FileText className="mx-auto h-10 w-10 text-muted-foreground/40" />
              <p className="mt-3 text-sm font-medium">{t('No annotations yet')}</p>
              <p className="mt-1 text-xs text-muted-foreground">
                {t('Generate prompts to create your first annotation.')}
              </p>
            </div>
          ) : (
            <div className="space-y-3">
              {annotations.map((annotation) => (
                <AnnotationCard
                  key={annotation.annotation_id}
                  annotation={annotation}
                  onClick={() => setSelectedAnnotation(annotation)}
                  isSelected={
                    selectedAnnotation?.annotation_id === annotation.annotation_id
                  }
                />
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Export Modal */}
      {exportModalOpen && (
        <ExportModal
          onClose={() => setExportModalOpen(false)}
          onExport={handleExport}
        />
      )}
    </div>
  )
}

interface AnnotationCardProps {
  annotation: Annotation
  onClick: () => void
  isSelected: boolean
}

function AnnotationCard({ annotation, onClick, isSelected }: AnnotationCardProps) {
  const { t } = useLanguage()
  return (
    <div
      onClick={onClick}
      className={`surface-lift cursor-pointer rounded-2xl border p-5 transition-all ${
        isSelected
          ? 'border-primary bg-accent shadow-md'
          : 'border-border/60 bg-card hover:border-foreground/20'
      }`}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="flex min-w-0 items-start gap-3">
          <div className="grid h-10 w-10 flex-shrink-0 place-items-center rounded-xl bg-primary/10 text-primary">
            <FileText className="h-4 w-4" />
          </div>
          <div className="min-w-0 space-y-1">
            <div className="truncate text-sm font-semibold">{annotation.batch_id}</div>
            <div className="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-muted-foreground">
              <span>{t('Episode {episode}', { episode: annotation.episode })}</span>
              <span>·</span>
              <span>{t('Generation #{count}', { count: annotation.generation_count })}</span>
            </div>
          </div>
        </div>
        <div className="flex flex-shrink-0 flex-wrap items-center justify-end gap-1.5">
          {annotation.has_manual_edit && (
            <Badge variant="warning">{t('Edited')}</Badge>
          )}
          {annotation.comparison_status === 'completed' &&
            annotation.quality_score !== null && (
              <Badge variant={annotation.quality_score >= 4 ? 'success' : 'secondary'}>
                ★ {annotation.quality_score.toFixed(1)}
              </Badge>
            )}
          {annotation.comparison_status === 'pending' && (
            <Badge variant="secondary">
              <Clock className="h-3 w-3" />
              {t('Pending')}
            </Badge>
          )}
          {annotation.comparison_status === 'comparing' && (
            <Badge variant="brand">
              <Clock className="h-3 w-3" />
              {t('Comparing')}
            </Badge>
          )}
        </div>
      </div>
    </div>
  )
}

interface ExportModalProps {
  onClose: () => void
  onExport: (format: 'json' | 'jsonl' | 'markdown') => void
}

function ExportModal({ onClose, onExport }: ExportModalProps) {
  const { t } = useLanguage()
  const [format, setFormat] = useState<'json' | 'jsonl' | 'markdown'>('json')

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm"
      onClick={onClose}
    >
      <div onClick={(e) => e.stopPropagation()}>
        <Card className="w-full max-w-md shadow-[var(--shadow-floating)]">
          <CardHeader>
            <CardTitle>{t('Export annotations')}</CardTitle>
          </CardHeader>
          <CardContent className="space-y-5">
            <div className="space-y-2">
              <label className="text-sm font-medium">{t('Format')}</label>
              <Tabs
                value={format}
                onValueChange={(v) => setFormat(v as typeof format)}
              >
                <TabsList className="grid w-full grid-cols-3">
                  <TabsTrigger value="json">JSON</TabsTrigger>
                  <TabsTrigger value="jsonl">JSONL</TabsTrigger>
                  <TabsTrigger value="markdown">Markdown</TabsTrigger>
                </TabsList>
              </Tabs>
            </div>
            <div className="flex justify-end gap-2">
              <Button variant="outline" onClick={onClose}>
                {t('Cancel')}
              </Button>
              <Button onClick={() => { onExport(format); onClose() }}>
                <Download className="h-4 w-4" />
                {t('Export')}
              </Button>
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  )
}
