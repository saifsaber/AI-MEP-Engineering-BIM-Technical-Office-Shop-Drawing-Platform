export type ApiError = {
  status: number
  code: string
  message: string
}

export type Project = {
  project_id: string
  name: string
  stage: 'CONCEPT' | 'DESIGN' | 'BIM' | 'SHOP' | 'AUTHORITY' | 'AS_BUILT'
  revision_id: string
}

export type BaselineSummary = {
  baseline_set_id: string
  status: 'DRAFT' | 'APPROVED' | 'SUPERSEDED'
  non_regulatory_demo: boolean
}

export type Job = {
  job_id: string
  kind: string
  status: 'QUEUED' | 'RUNNING' | 'SUCCEEDED' | 'FAILED' | 'CANCELLED' | 'BLOCKED'
  progress_percent?: number | null
  attempt_count?: number
  max_attempts?: number
  last_error?: string | null
  message?: string | null
}

export type Artifact = {
  artifact_id: string
  file_format: string
  file_name: string
  sha256: string
  size_bytes: number
  package_id: string
  snapshot_id: string
  draft: boolean
}

export type ReviewItem = {
  code: string
  severity: 'info' | 'warning' | 'error' | 'blocker'
  title: string
  detail: string
  object_id?: string | null
}

const BASE = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '')
const TENANT_ID = (import.meta.env.VITE_TENANT_ID || '').trim()

function tenantHeaders(extra?: HeadersInit): HeadersInit {
  if (!TENANT_ID) {
    throw { status: 0, code: 'TENANT_CONFIG_MISSING', message: 'VITE_TENANT_ID is required for the local API' } satisfies ApiError
  }
  return { 'X-Tenant-Id': TENANT_ID, ...(extra || {}) }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${BASE}${path}`, {
    ...init,
    headers: tenantHeaders({
      Accept: 'application/json',
      'Content-Type': 'application/json',
      ...(init?.headers || {}),
    }),
  })

  if (!response.ok) {
    let message = `Request failed with HTTP ${response.status}`
    let code = 'HTTP_ERROR'
    try {
      const body = await response.json()
      const detail = typeof body.detail === 'object' && body.detail ? body.detail : body
      message = detail.message || (typeof body.detail === 'string' ? body.detail : '') || message
      code = detail.code || body.code || code
    } catch {
      // preserve generic message when body is not JSON
    }
    throw { status: response.status, code, message } satisfies ApiError
  }

  if (response.status === 204) return undefined as T
  return response.json() as Promise<T>
}

export const api = {
  getProject(projectId: string) {
    return request<Project>(`/projects/${encodeURIComponent(projectId)}`)
  },
  getBaseline(projectId: string) {
    return request<BaselineSummary>(`/projects/${encodeURIComponent(projectId)}/baseline`)
  },
  listJobs(projectId: string) {
    return request<Job[]>(`/projects/${encodeURIComponent(projectId)}/jobs`)
  },
  listReview(projectId: string) {
    return request<ReviewItem[]>(`/projects/${encodeURIComponent(projectId)}/review`)
  },
  listArtifacts(projectId: string) {
    return request<Artifact[]>(`/projects/${encodeURIComponent(projectId)}/artifacts`)
  },
  async downloadArtifact(projectId: string, artifactId: string) {
    const response = await fetch(
      `${BASE}/projects/${encodeURIComponent(projectId)}/artifacts/${encodeURIComponent(artifactId)}/download`,
      { headers: tenantHeaders({ Accept: 'application/octet-stream' }) },
    )
    if (!response.ok) {
      let message = 'Artifact download failed'
      let code = 'ARTIFACT_DOWNLOAD_FAILED'
      try {
        const body = await response.json()
        const detail = typeof body.detail === 'object' && body.detail ? body.detail : body
        message = detail.message || message
        code = detail.code || code
      } catch {
        // keep generic download error
      }
      throw { status: response.status, code, message } satisfies ApiError
    }
    return response.blob()
  },
  createProject(input: { name: string; stage: Project['stage'] }) {
    return request<Project>('/projects', { method: 'POST', body: JSON.stringify(input) })
  },
  async uploadSource(projectId: string, file: File) {
    const form = new FormData()
    form.append('file', file)
    const bytes = await file.arrayBuffer()
    const digest = await crypto.subtle.digest('SHA-256', bytes)
    const hex = Array.from(new Uint8Array(digest), (b) => b.toString(16).padStart(2, '0')).join('')
    const idempotencyKey = `upload-${projectId}-${hex}`
    const response = await fetch(`${BASE}/projects/${encodeURIComponent(projectId)}/imports`, {
      method: 'POST',
      body: form,
      headers: tenantHeaders({
        Accept: 'application/json',
        'Idempotency-Key': idempotencyKey,
      }),
    })
    if (!response.ok) {
      let message = 'Upload failed'
      let code = 'UPLOAD_FAILED'
      try {
        const body = await response.json()
        const detail = typeof body.detail === 'object' && body.detail ? body.detail : body
        message = detail.message || message
        code = detail.code || code
      } catch {
        // keep generic upload error
      }
      throw { status: response.status, code, message } satisfies ApiError
    }
    return response.json() as Promise<Job>
  },
  retryJob(projectId: string, jobId: string) {
    return request<Job>(`/projects/${encodeURIComponent(projectId)}/jobs/${encodeURIComponent(jobId)}/retry`, { method: 'POST' })
  },
  cancelJob(projectId: string, jobId: string) {
    return request<Job>(`/projects/${encodeURIComponent(projectId)}/jobs/${encodeURIComponent(jobId)}/cancel`, { method: 'POST' })
  },
}
