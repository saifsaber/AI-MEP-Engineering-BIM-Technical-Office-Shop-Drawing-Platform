import { FormEvent, useEffect, useMemo, useState } from 'react'
import {
  AlertTriangle, Boxes, CheckCircle2, CircleDashed, FileUp, Languages, LoaderCircle,
  RefreshCw, ShieldCheck, SquareActivity, XCircle,
} from 'lucide-react'
import { api, type ApiError, type Artifact, type BaselineSummary, type Job, type Project, type ReviewItem } from './lib/api'
import { t, type Locale } from './lib/i18n'

type LoadState = 'idle' | 'loading' | 'ready' | 'error'

export function App() {
  const [locale, setLocale] = useState<Locale>('en')
  const [projectInput, setProjectInput] = useState('')
  const [activeProjectId, setActiveProjectId] = useState('')
  const [project, setProject] = useState<Project | null>(null)
  const [baseline, setBaseline] = useState<BaselineSummary | null>(null)
  const [jobs, setJobs] = useState<Job[]>([])
  const [review, setReview] = useState<ReviewItem[]>([])
  const [artifacts, setArtifacts] = useState<Artifact[]>([])
  const [capabilityErrors, setCapabilityErrors] = useState<Record<'baseline' | 'jobs' | 'review' | 'artifacts', ApiError | null>>({
    baseline: null,
    jobs: null,
    review: null,
    artifacts: null,
  })
  const [state, setState] = useState<LoadState>('idle')
  const [error, setError] = useState<ApiError | null>(null)

  useEffect(() => {
    document.documentElement.lang = locale
    document.documentElement.dir = locale === 'ar' ? 'rtl' : 'ltr'
  }, [locale])

  async function loadProject(projectId: string) {
    setActiveProjectId(projectId)
    setState('loading')
    setError(null)
    setCapabilityErrors({ baseline: null, jobs: null, review: null, artifacts: null })

    try {
      const nextProject = await api.getProject(projectId)
      setProject(nextProject)

      const [baselineResult, jobsResult, reviewResult, artifactsResult] = await Promise.allSettled([
        api.getBaseline(projectId),
        api.listJobs(projectId),
        api.listReview(projectId),
        api.listArtifacts(projectId),
      ])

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
      setState('ready')
    } catch (e) {
      setProject(null)
      setBaseline(null)
      setJobs([])
      setReview([])
      setArtifacts([])
      setCapabilityErrors({ baseline: null, jobs: null, review: null, artifacts: null })
      setError(e as ApiError)
      setState('error')
    }
  }

  function submit(e: FormEvent) {
    e.preventDefault()
    const value = projectInput.trim()
    if (value) void loadProject(value)
  }

  const blockers = useMemo(() => review.filter((item) => item.severity === 'blocker' || item.severity === 'error'), [review])
  const gateUnknown = Boolean(capabilityErrors.baseline || capabilityErrors.review || !baseline)
  const gateStatus = blockers.length || gateUnknown ? 'blocked' : 'ready'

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
                  onChange={(e) => setProjectInput(e.target.value)}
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
          {state === 'error' && <ErrorPanel locale={locale} error={error} retry={() => activeProjectId && loadProject(activeProjectId)} />}

          {state === 'ready' && project && (
            <>
              <section className="summary-grid" aria-label="Project summary">
                <Metric title={t(locale, 'project')} value={project.name} meta={project.project_id} />
                <Metric title={t(locale, 'stage')} value={project.stage} meta={project.revision_id} />
                <Metric
                  title={t(locale, 'baseline')}
                  value={baseline?.status ?? 'UNKNOWN'}
                  meta={capabilityErrors.baseline ? `Unavailable · ${capabilityErrors.baseline.code}` : baseline?.non_regulatory_demo ? t(locale, 'nonRegDemo') : baseline?.baseline_set_id ?? '—'}
                  tone={baseline?.status === 'APPROVED' && !baseline.non_regulatory_demo && !capabilityErrors.baseline ? 'good' : 'warn'}
                />
                <Metric
                  title={t(locale, 'review')}
                  value={gateStatus === 'ready' ? t(locale, 'ready') : t(locale, 'blocked')}
                  meta={capabilityErrors.review ? `Review unavailable · ${capabilityErrors.review.code}` : `${blockers.length} blocking findings`}
                  tone={gateStatus === 'ready' ? 'good' : 'bad'}
                />
              </section>

              <section className="workspace-grid">
                <article className="panel">
                  <PanelHeader icon={<SquareActivity />} title={t(locale, 'imports')} />
                  <JobList jobs={jobs} error={capabilityErrors.jobs} locale={locale} projectId={project.project_id} onRefresh={() => loadProject(project.project_id)} />
                </article>

                <article className="panel">
                  <PanelHeader icon={<ShieldCheck />} title={t(locale, 'review')} />
                  <ReviewList review={review} error={capabilityErrors.review} locale={locale} />
                </article>
              </section>

              <article className="panel upload-panel">
                <PanelHeader icon={<FileUp />} title={t(locale, 'upload')} />
                <UploadControl projectId={project.project_id} locale={locale} onQueued={() => loadProject(project.project_id)} />
              </article>

              <article className="panel upload-panel">
                <PanelHeader icon={<Boxes />} title={t(locale, 'outputs')} />
                <ArtifactList artifacts={artifacts} error={capabilityErrors.artifacts} locale={locale} projectId={project.project_id} />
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

function Metric({ title, value, meta, tone = 'neutral' }: { title: string; value: string; meta: string; tone?: 'neutral' | 'good' | 'warn' | 'bad' }) {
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
  return <section className="state-panel"><CircleDashed /><h2>{t(locale, 'noProject')}</h2><p>{t(locale, 'selectHint')}</p></section>
}

function LoadingPanel({ locale }: { locale: Locale }) {
  return <section className="state-panel" aria-live="polite"><LoaderCircle className="spin" /><h2>{t(locale, 'loading')}</h2></section>
}

function ErrorPanel({ locale, error, retry }: { locale: Locale; error: ApiError | null; retry: () => void }) {
  return (
    <section className="state-panel error" role="alert">
      <AlertTriangle />
      <h2>{t(locale, 'disconnected')}</h2>
      <p>{error ? `${error.code}: ${error.message}` : 'Unknown API error'}</p>
      <button type="button" onClick={retry}><RefreshCw />{t(locale, 'retry')}</button>
    </section>
  )
}

function JobList({ jobs, error, locale, projectId, onRefresh }: { jobs: Job[]; error: ApiError | null; locale: Locale; projectId: string; onRefresh: () => void }) {
  if (error) return <CapabilityError error={error} />
  if (!jobs.length) return <p className="muted">{t(locale, 'noJobs')}</p>
  return (
    <div className="stack-list">
      {jobs.map((job) => (
        <div className="list-row" key={job.job_id}>
          <StatusIcon status={job.status} />
          <div className="grow">
            <strong>{job.kind}</strong>
            <span>{job.job_id}</span>
            {typeof job.attempt_count === 'number' && typeof job.max_attempts === 'number' && (
              <span>{t(locale, 'attempts')}: {job.attempt_count}/{job.max_attempts}</span>
            )}
            {job.last_error && <span className="job-error">{job.last_error}</span>}
            {typeof job.progress_percent === 'number' && (
              <div className="progress" aria-label={`${job.progress_percent}%`}>
                <span style={{ width: `${Math.max(0, Math.min(100, job.progress_percent))}%` }} />
              </div>
            )}
          </div>
          <span className={`pill status-${job.status.toLowerCase()}`}>{job.status}</span>
          {job.status === 'FAILED' && (
            <button
              type="button"
              className="ghost-button"
              onClick={async () => { await api.retryJob(projectId, job.job_id); onRefresh() }}
            >
              {t(locale, 'retryJob')}
            </button>
          )}
          {['QUEUED', 'RUNNING'].includes(job.status) && (
            <button
              type="button"
              className="ghost-button"
              onClick={async () => { await api.cancelJob(projectId, job.job_id); onRefresh() }}
            >
              {t(locale, 'cancel')}
            </button>
          )}
        </div>
      ))}
    </div>
  )
}

function ReviewList({ review, error, locale }: { review: ReviewItem[]; error: ApiError | null; locale: Locale }) {
  if (error) return <CapabilityError error={error} />
  if (!review.length) return <p className="muted">{t(locale, 'noReview')}</p>
  return (
    <div className="stack-list">
      {review.map((item, index) => (
        <div className="list-row review-row" key={`${item.code}-${item.object_id ?? index}`}>
          {item.severity === 'blocker' || item.severity === 'error' ? <XCircle /> : <AlertTriangle />}
          <div className="grow">
            <strong>{item.title}</strong>
            <span>{item.code}{item.object_id ? ` · ${item.object_id}` : ''}</span>
            <p>{item.detail}</p>
          </div>
          <span className={`pill severity-${item.severity}`}>{item.severity}</span>
        </div>
      ))}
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

function StatusIcon({ status }: { status: Job['status'] }) {  if (status === 'SUCCEEDED') return <CheckCircle2 className="status-good" />
  if (status === 'FAILED' || status === 'BLOCKED') return <XCircle className="status-bad" />
  return <LoaderCircle className={status === 'RUNNING' ? 'spin' : ''} />
}

function UploadControl({ projectId, locale, onQueued }: { projectId: string; locale: Locale; onQueued: () => void }) {
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')

  async function onChange(file?: File) {
    if (!file) return
    setBusy(true)
    setMessage('')
    try {
      const job = await api.uploadSource(projectId, file)
      setMessage(`Queued ${job.job_id}`)
      onQueued()
    } catch (e) {
      const err = e as ApiError
      setMessage(`${err.code}: ${err.message}`)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="upload-control">
      <p>{t(locale, 'uploadHint')}</p>
      <label className="file-button">
        <FileUp />
        <span>{busy ? t(locale, 'loading') : t(locale, 'upload')}</span>
        <input type="file" hidden disabled={busy} onChange={(e) => void onChange(e.target.files?.[0])} />
      </label>
      <div aria-live="polite" className="muted">{message}</div>
    </div>
  )
}


function ArtifactList({ artifacts, error, locale, projectId }: { artifacts: Artifact[]; error: ApiError | null; locale: Locale; projectId: string }) {
  const [message, setMessage] = useState('')

  if (error) return <CapabilityError error={error} />
  if (!artifacts.length) return <p className="muted">{t(locale, 'noArtifacts')}</p>

  async function download(item: Artifact) {
    setMessage('')
    try {
      const blob = await api.downloadArtifact(projectId, item.artifact_id)
      const url = URL.createObjectURL(blob)
      const anchor = document.createElement('a')
      anchor.href = url
      anchor.download = item.file_name
      document.body.appendChild(anchor)
      anchor.click()
      anchor.remove()
      URL.revokeObjectURL(url)
      setMessage(item.file_name)
    } catch (e) {
      const err = e as ApiError
      setMessage(`${err.code}: ${err.message}`)
    }
  }

  return (
    <div className="stack-list">
      {artifacts.map((item) => (
        <div className="list-row" key={item.artifact_id}>
          <Boxes />
          <div className="grow">
            <strong>{item.file_name}</strong>
            <span>{item.file_format} · {item.size_bytes} bytes · {item.draft ? 'DRAFT' : 'ISSUED'}</span>
            <span>{item.snapshot_id}</span>
          </div>
          <button type="button" className="ghost-button" onClick={() => void download(item)}>
            {t(locale, 'download')}
          </button>
        </div>
      ))}
      <div aria-live="polite" className="muted">{message}</div>
    </div>
  )
}
