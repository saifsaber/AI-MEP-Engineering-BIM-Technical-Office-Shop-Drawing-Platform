import { FormEvent, useEffect, useMemo, useRef, useState } from 'react'
import {
  AlertTriangle, Boxes, CheckCircle2, CircleDashed, FileUp, Languages, LoaderCircle,
  RefreshCw, ShieldCheck, SquareActivity, XCircle,
} from 'lucide-react'
import {
  api,
  type ApiError,
  type ArtifactView,
  type BaselineSet,
  type Check,
  type Job,
  type JobView,
  type ProjectView,
} from './lib/api'
import { t, type Locale } from './lib/i18n'

type LoadState = 'idle' | 'loading' | 'ready' | 'error'

export function App() {
  const [locale, setLocale] = useState<Locale>('en')
  const [projectInput, setProjectInput] = useState('')
  const [activeProjectId, setActiveProjectId] = useState('')
  const [projectView, setProjectView] = useState<ProjectView | null>(null)
  const [baseline, setBaseline] = useState<BaselineSet | null>(null)
  const [jobs, setJobs] = useState<JobView[]>([])
  const [review, setReview] = useState<Check[]>([])
  const [artifacts, setArtifacts] = useState<ArtifactView[]>([])
  const [capabilityErrors, setCapabilityErrors] = useState<Record<'baseline' | 'jobs' | 'review' | 'artifacts', ApiError | null>>({
    baseline: null,
    jobs: null,
    review: null,
    artifacts: null,
  })
  const [state, setState] = useState<LoadState>('idle')
  const [error, setError] = useState<ApiError | null>(null)
  const activeProjectRef = useRef('')
  const projectGeneration = useRef(0)
  const capabilitySequence = useRef(0)

  useEffect(() => {
    document.documentElement.lang = locale
    document.documentElement.dir = locale === 'ar' ? 'rtl' : 'ltr'
  }, [locale])

  async function refreshCapabilities(projectId: string, generation: number) {
    if (activeProjectRef.current !== projectId || generation !== projectGeneration.current) return false
    const sequence = ++capabilitySequence.current
    const [baselineResult, jobsResult, reviewResult, artifactsResult] = await Promise.allSettled([
      api.getBaseline(projectId),
      api.listJobs(projectId),
      api.listReview(projectId),
      api.listArtifacts(projectId),
    ])
    if (activeProjectRef.current !== projectId || generation !== projectGeneration.current
        || sequence !== capabilitySequence.current) return false

    setBaseline(baselineResult.status === 'fulfilled' ? baselineResult.value : null)
    setJobs(jobsResult.status === 'fulfilled' ? jobsResult.value : [])
    setReview(reviewResult.status === 'fulfilled' ? reviewResult.value : [])
    setArtifacts(artifactsResult.status === 'fulfilled' ? artifactsResult.value : [])
    setCapabilityErrors({
      baseline: baselineResult.status === 'rejected' ? baselineResult.reason as ApiError : null,
      jobs: jobsResult.status === 'rejected' ? jobsResult.reason as ApiError : null,
      review: reviewResult.status === 'rejected' ? reviewResult.reason as ApiError : null,
      artifacts: artifactsResult.status === 'rejected' ? artifactsResult.reason as ApiError : null,
    })
    return true
  }

  async function loadProject(projectId: string) {
    activeProjectRef.current = projectId
    const generation = ++projectGeneration.current
    capabilitySequence.current += 1
    setActiveProjectId(projectId)
    setState('loading')
    setError(null)
    setCapabilityErrors({ baseline: null, jobs: null, review: null, artifacts: null })

    try {
      const nextProject = await api.getProject(projectId)
      if (activeProjectRef.current !== projectId || generation !== projectGeneration.current) return
      setProjectView(nextProject)
      if (await refreshCapabilities(projectId, generation)) setState('ready')
    } catch (caught) {
      if (activeProjectRef.current !== projectId || generation !== projectGeneration.current) return
      setProjectView(null)
      setBaseline(null)
      setJobs([])
      setReview([])
      setArtifacts([])
      setCapabilityErrors({ baseline: null, jobs: null, review: null, artifacts: null })
      setError(caught as ApiError)
      setState('error')
    }
  }

  useEffect(() => {
    if (state !== 'ready' || !activeProjectId
        || !jobs.some((view) => view.job.status === 'QUEUED' || view.job.status === 'RUNNING')) return
    const generation = projectGeneration.current
    let cancelled = false
    let timer = window.setTimeout(async function poll() {
      await refreshCapabilities(activeProjectId, generation)
      if (!cancelled) timer = window.setTimeout(poll, 2500)
    }, 2500)
    return () => { cancelled = true; window.clearTimeout(timer) }
  }, [activeProjectId, jobs, state])

  function submit(event: FormEvent) {
    event.preventDefault()
    const value = projectInput.trim()
    if (value) void loadProject(value)
  }

  const blockers = useMemo(
    () => review.filter((item) =>
      item.outcome === 'FAIL'
      || item.outcome === 'BLOCKED'
      || item.outcome === 'NOT_EVALUATED'
      || item.verification !== 'VERIFIED'
      || item.freshness !== 'CURRENT'
      || item.conflict === 'UNRESOLVED'
    ),
    [review],
  )

  const baselineProfessional = baseline?.status === 'APPROVED' && baseline.non_regulatory_demo === false
  // T-003 has no authoritative, snapshot-bound gate endpoint yet. Check listings
  // are evidence for a reviewer, never an approval or issue decision.
  const gateReady = false

  const project = projectView?.project
  const revision = projectView?.head_revision
  const displayedGeneration = projectGeneration.current

  return (
    <div className="app-shell">
      <aside className="rail" aria-label="Primary navigation">
        <div className="brand-mark" aria-hidden="true">MEP</div>
        <nav>
          <NavIcon label={t(locale, 'project')} icon={<Boxes />} active />
          <NavIcon label={t(locale, 'imports')} icon={<SquareActivity />} />
          <NavIcon label={t(locale, 'review')} icon={<ShieldCheck />} />
        </nav>
      </aside>

      <div className="page">
        <header className="topbar">
          <div>
            <p className="eyebrow">{t(locale, 'workspace')}</p>
            <h1>{t(locale, 'product')}</h1>
          </div>
          <button
            className="icon-button"
            type="button"
            aria-label={t(locale, 'accessibility')}
            onClick={() => setLocale((current) => current === 'en' ? 'ar' : 'en')}
          >
            <Languages />
            <span>{locale === 'en' ? t(locale, 'arabic') : t(locale, 'english')}</span>
          </button>
        </header>

        <main>
          <section className="hero-card">
            <form className="project-picker" onSubmit={submit}>
              <label htmlFor="project-id">{t(locale, 'projectId')}</label>
              <div className="input-row">
                <input
                  id="project-id"
                  value={projectInput}
                  onChange={(event) => setProjectInput(event.target.value)}
                  placeholder="project-demo"
                  autoComplete="off"
                />
                <button type="submit" disabled={!projectInput.trim() || state === 'loading'}>
                  {state === 'loading' ? <LoaderCircle className="spin" /> : <RefreshCw />}
                  {t(locale, 'open')}
                </button>
              </div>
              <p>{t(locale, 'selectHint')}</p>
            </form>
          </section>

          {state === 'idle' && <EmptyPanel locale={locale} />}
          {state === 'loading' && <LoadingPanel locale={locale} />}
          {state === 'error' && (
            <ErrorPanel
              locale={locale}
              error={error}
              retry={() => activeProjectId && void loadProject(activeProjectId)}
            />
          )}

          {state === 'ready' && project && revision && (
            <>
              <section className="summary-grid" aria-label="Project summary">
                <Metric title={t(locale, 'project')} value={project.name} meta={project.project_id} />
                <Metric title={t(locale, 'stage')} value={project.stage} meta={revision.revision_id} />
                <Metric
                  title={t(locale, 'baseline')}
                  value={baseline?.status ?? 'UNKNOWN'}
                  meta={
                    capabilityErrors.baseline
                      ? `Unavailable · ${capabilityErrors.baseline.code}`
                      : baseline?.non_regulatory_demo
                        ? t(locale, 'nonRegDemo')
                        : baseline?.baseline_set_id ?? '—'
                  }
                  tone={baselineProfessional && !capabilityErrors.baseline ? 'good' : 'warn'}
                />
                <Metric
                  title={t(locale, 'review')}
                  value={gateReady ? t(locale, 'ready') : t(locale, 'blocked')}
                  meta={
                    capabilityErrors.review
                      ? `Review unavailable · ${capabilityErrors.review.code}`
                      : review.length === 0
                        ? 'No required review checks available'
                        : blockers.length
                          ? `${blockers.length} blocking checks`
                          : 'Authoritative gate evaluation unavailable'
                  }
                  tone={gateReady ? 'good' : 'bad'}
                />
              </section>

              <section className="workspace-grid">
                <article className="panel">
                  <PanelHeader icon={<SquareActivity />} title={t(locale, 'imports')} />
                  <JobList
                    key={project.project_id}
                    jobs={jobs}
                    error={capabilityErrors.jobs}
                    locale={locale}
                    projectId={project.project_id}
                    onRefresh={() => void refreshCapabilities(project.project_id, displayedGeneration)}
                  />
                </article>

                <article className="panel">
                  <PanelHeader icon={<ShieldCheck />} title={t(locale, 'review')} />
                  <ReviewList review={review} error={capabilityErrors.review} locale={locale} />
                </article>
              </section>

              <article className="panel upload-panel">
                <PanelHeader icon={<FileUp />} title={t(locale, 'upload')} />
                <UploadControl
                  key={project.project_id}
                  projectId={project.project_id}
                  locale={locale}
                  onQueued={() => void refreshCapabilities(project.project_id, displayedGeneration)}
                />
              </article>

              <article className="panel upload-panel">
                <PanelHeader icon={<Boxes />} title={t(locale, 'outputs')} />
                <ArtifactList
                  key={project.project_id}
                  artifacts={artifacts}
                  error={capabilityErrors.artifacts}
                  locale={locale}
                  projectId={project.project_id}
                />
              </article>
            </>
          )}
        </main>
      </div>
    </div>
  )
}

function NavIcon({ label, icon, active = false }: { label: string; icon: React.ReactNode; active?: boolean }) {
  return <button type="button" className={`nav-icon ${active ? 'active' : ''}`} aria-label={label}>{icon}</button>
}

function Metric({ title, value, meta, tone = 'neutral' }: {
  title: string
  value: string
  meta: string
  tone?: 'neutral' | 'good' | 'warn' | 'bad'
}) {
  return (
    <article className={`metric tone-${tone}`}>
      <span>{title}</span>
      <strong>{value}</strong>
      <small>{meta}</small>
    </article>
  )
}

function PanelHeader({ icon, title }: { icon: React.ReactNode; title: string }) {
  return <div className="panel-title"><span>{icon}</span><h2>{title}</h2></div>
}

function EmptyPanel({ locale }: { locale: Locale }) {
  return (
    <section className="state-panel">
      <CircleDashed />
      <h2>{t(locale, 'noProject')}</h2>
      <p>{t(locale, 'selectHint')}</p>
    </section>
  )
}

function LoadingPanel({ locale }: { locale: Locale }) {
  return (
    <section className="state-panel" aria-live="polite">
      <LoaderCircle className="spin" />
      <h2>{t(locale, 'loading')}</h2>
    </section>
  )
}

function ErrorPanel({ locale, error, retry }: {
  locale: Locale
  error: ApiError | null
  retry: () => void
}) {
  return (
    <section className="state-panel error" role="alert">
      <AlertTriangle />
      <h2>{t(locale, 'disconnected')}</h2>
      <p>{error ? `${error.code}: ${error.message}` : 'Unknown API error'}</p>
      <button type="button" onClick={retry}><RefreshCw />{t(locale, 'retry')}</button>
    </section>
  )
}

function JobList({ jobs, error, locale, projectId, onRefresh }: {
  jobs: JobView[]
  error: ApiError | null
  locale: Locale
  projectId: string
  onRefresh: () => void
}) {
  const pendingRef = useRef(new Set<string>())
  const [pending, setPending] = useState<string[]>([])
  const [actionErrors, setActionErrors] = useState<Record<string, string>>({})

  async function runAction(kind: 'retry' | 'cancel', jobId: string) {
    if (pendingRef.current.has(jobId)) return
    pendingRef.current.add(jobId)
    setPending(Array.from(pendingRef.current))
    setActionErrors((current) => ({ ...current, [jobId]: '' }))
    try {
      if (kind === 'retry') await api.retryJob(projectId, jobId)
      else await api.cancelJob(projectId, jobId)
    } catch (caught) {
      const apiError = caught as ApiError
      setActionErrors((current) => ({ ...current, [jobId]: `${apiError.code}: ${apiError.message}` }))
    } finally {
      pendingRef.current.delete(jobId)
      setPending(Array.from(pendingRef.current))
      onRefresh()
    }
  }

  if (error) return <CapabilityError error={error} />
  if (!jobs.length) return <p className="muted">{t(locale, 'noJobs')}</p>

  return (
    <div className="stack-list">
      {jobs.map((view) => {
        const job = view.job
        const statusLabel = job.status ?? 'UNKNOWN'
        return (
          <div className="list-row" key={job.job_id}>
            <StatusIcon status={job.status} />
            <div className="grow">
              <strong>{job.kind}</strong>
              <span>{job.job_id}</span>
              <span>{t(locale, 'attempts')}: {job.attempt}/{view.max_attempts}</span>
              {view.last_error && <span className="job-error">{view.last_error}</span>}
              {actionErrors[job.job_id] && <span className="job-error" role="alert">{actionErrors[job.job_id]}</span>}
              {(job.status === 'QUEUED' || job.status === 'RUNNING') && (
                <div className="progress" aria-label={job.status}>
                  <span className="progress-indeterminate" />
                </div>
              )}
            </div>
            <span className={`pill status-${statusLabel.toLowerCase()}`}>{statusLabel}</span>
            {view.retryable && (
              <button
                type="button"
                className="ghost-button"
                disabled={pending.includes(job.job_id)}
                onClick={() => { void runAction('retry', job.job_id) }}
              >
                {t(locale, 'retryJob')}
              </button>
            )}
            {(job.status === 'QUEUED' || job.status === 'RUNNING') && (
              <button
                type="button"
                className="ghost-button"
                disabled={pending.includes(job.job_id)}
                onClick={() => { void runAction('cancel', job.job_id) }}
              >
                {t(locale, 'cancel')}
              </button>
            )}
          </div>
        )
      })}
    </div>
  )
}

function ReviewList({ review, error, locale }: {
  review: Check[]
  error: ApiError | null
  locale: Locale
}) {
  if (error) return <CapabilityError error={error} />
  if (!review.length) return <p className="muted">{t(locale, 'noReview')}</p>

  return (
    <div className="stack-list">
      {review.map((item) => {
        const bad = item.outcome === 'FAIL' || item.outcome === 'BLOCKED'
        return (
          <div className="list-row review-row" key={item.check_id}>
            {bad ? <XCircle /> : item.outcome === 'PASS' ? <CheckCircle2 /> : <AlertTriangle />}
            <div className="grow">
              <strong>{item.reason_code || item.check_id}</strong>
              <span>{item.object_ids.join(', ') || 'No object IDs'}</span>
              <p>
                {item.outcome} · {item.verification} · {item.freshness} · {item.conflict}
              </p>
            </div>
            <span className={`pill check-${item.outcome.toLowerCase()}`}>{item.outcome}</span>
          </div>
        )
      })}
    </div>
  )
}

function CapabilityError({ error }: { error: ApiError }) {
  return (
    <div className="capability-error" role="status">
      <AlertTriangle />
      <div>
        <strong>Capability unavailable</strong>
        <span>{error.code}: {error.message}</span>
      </div>
    </div>
  )
}

function StatusIcon({ status }: { status: Job['status'] }) {
  if (status === 'SUCCEEDED') return <CheckCircle2 className="status-good" />
  if (status === 'FAILED' || status === 'OUTCOME_UNKNOWN') return <XCircle className="status-bad" />
  if (status === 'CANCELLED') return <XCircle />
  return <LoaderCircle className={status === 'RUNNING' ? 'spin' : ''} />
}

function UploadControl({ projectId, locale, onQueued }: {
  projectId: string
  locale: Locale
  onQueued: () => void
}) {
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')

  async function onChange(file?: File) {
    if (!file) return
    setBusy(true)
    setMessage('')
    try {
      const result = await api.uploadSource(projectId, file)
      setMessage(`Queued ${result.job.job_id}`)
      onQueued()
    } catch (caught) {
      const apiError = caught as ApiError
      setMessage(`${apiError.code}: ${apiError.message}`)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="upload-control">
      <p>{t(locale, 'uploadHint')}</p>
      <label className="file-button" htmlFor="source-file">
        <FileUp />
        <span>{busy ? t(locale, 'loading') : t(locale, 'upload')}</span>
        <input
          id="source-file"
          type="file"
          className="file-input"
          disabled={busy}
          onChange={(event) => void onChange(event.target.files?.[0])}
        />
      </label>
      <div aria-live="polite" className="muted">{message}</div>
    </div>
  )
}

function ArtifactList({ artifacts, error, locale, projectId }: {
  artifacts: ArtifactView[]
  error: ApiError | null
  locale: Locale
  projectId: string
}) {
  const [message, setMessage] = useState('')

  if (error) return <CapabilityError error={error} />
  if (!artifacts.length) return <p className="muted">{t(locale, 'noArtifacts')}</p>

  async function download(item: ArtifactView) {
    setMessage('')
    try {
      const blob = await api.downloadArtifact(projectId, item.artifact.artifact_id)
      const url = URL.createObjectURL(blob)
      const anchor = document.createElement('a')
      anchor.href = url
      anchor.download = item.file_name
      document.body.appendChild(anchor)
      anchor.click()
      anchor.remove()
      URL.revokeObjectURL(url)
      setMessage(item.file_name)
    } catch (caught) {
      const apiError = caught as ApiError
      setMessage(`${apiError.code}: ${apiError.message}`)
    }
  }

  return (
    <div className="stack-list">
      {artifacts.map((item) => {
        const artifact = item.artifact
        return (
          <div className="list-row" key={artifact.artifact_id}>
            <Boxes />
            <div className="grow">
              <strong>{item.file_name}</strong>
              <span>
                {artifact.file_format} · {artifact.size_bytes} bytes · {artifact.draft ? 'DRAFT' : 'ISSUED'}
              </span>
              <span>{item.snapshot_id}</span>
            </div>
            <button type="button" className="ghost-button" onClick={() => void download(item)}>
              {t(locale, 'download')}
            </button>
          </div>
        )
      })}
      <div aria-live="polite" className="muted">{message}</div>
    </div>
  )
}
