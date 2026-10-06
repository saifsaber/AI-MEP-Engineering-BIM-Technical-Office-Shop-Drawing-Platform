import type {
  Artifact,
  BaselineSet,
  Check,
  Job,
  Project,
  Revision,
} from '../generated/contracts'

export type { Artifact, BaselineSet, Check, Job, Project, Revision }

export type ApiError = {
  status: number
  code: string
  message: string
  details?: unknown[] | null
}

export type ProjectView = {
  project: Project
  head_revision: Revision
}

export type JobView = {
  job: Job
  max_attempts: number
  retryable: boolean
  last_error?: string | null
}

export type ImportView = JobView & {
  source_name: string
  size_bytes: number
  sha256: string
}

export type ArtifactView = {
  artifact: Artifact
  file_name: string
  package_id: string
  snapshot_id: string
}

const BASE = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '')
const TENANT_ID = (import.meta.env.VITE_TENANT_ID || '').trim()
const ACTOR_ID = (import.meta.env.VITE_ACTOR_ID || '').trim()

function identityHeaders(write: boolean, extra?: HeadersInit): HeadersInit {
  if (!TENANT_ID) {
    throw {
      status: 0,
      code: 'TENANT_CONFIG_MISSING',
      message: 'VITE_TENANT_ID is required for the API client',
    } satisfies ApiError
  }
  if (write && !ACTOR_ID) {
    throw {
      status: 0,
      code: 'ACTOR_CONFIG_MISSING',
      message: 'VITE_ACTOR_ID is required for write operations',
    } satisfies ApiError
  }
  return {
    'X-Tenant-Id': TENANT_ID,
    ...(write ? { 'X-Actor-Id': ACTOR_ID } : {}),
    ...(extra || {}),
  }
}

async function parseError(response: Response, fallback: string): Promise<ApiError> {
  let message = fallback
  let code = 'HTTP_ERROR'
  let details: unknown[] | null | undefined
  try {
    const body = await response.json()
    const detail = typeof body.detail === 'object' && body.detail ? body.detail : body
    message = detail.message || (typeof body.detail === 'string' ? body.detail : '') || message
    code = detail.code || body.code || code
    details = detail.details || body.details
  } catch {
    // Keep the transport-level fallback for non-JSON responses.
  }
  return { status: response.status, code, message, details }
}

async function request<T>(
  path: string,
  init?: RequestInit,
  options: { write?: boolean } = {},
): Promise<T> {
  const headers: HeadersInit = identityHeaders(Boolean(options.write), {
    Accept: 'application/json',
    ...(init?.body ? { 'Content-Type': 'application/json' } : {}),
    ...(init?.headers || {}),
  })
  const response = await fetch(`${BASE}${path}`, { ...init, headers })

  if (!response.ok) {
    throw await parseError(response, `Request failed with HTTP ${response.status}`)
  }
  if (response.status === 204) return undefined as T
  return response.json() as Promise<T>
}

export const api = {
  getProject(projectId: string) {
    return request<ProjectView>(`/projects/${encodeURIComponent(projectId)}`)
  },

  getBaseline(projectId: string) {
    return request<BaselineSet>(`/projects/${encodeURIComponent(projectId)}/baseline`)
  },

  listJobs(projectId: string) {
    return request<JobView[]>(`/projects/${encodeURIComponent(projectId)}/jobs`)
  },

  listReview(projectId: string) {
    return request<Check[]>(`/projects/${encodeURIComponent(projectId)}/review`)
  },

  listArtifacts(projectId: string) {
    return request<ArtifactView[]>(`/projects/${encodeURIComponent(projectId)}/artifacts`)
  },

  async downloadArtifact(projectId: string, artifactId: string) {
    const response = await fetch(
      `${BASE}/projects/${encodeURIComponent(projectId)}/artifacts/${encodeURIComponent(artifactId)}/download`,
      { headers: identityHeaders(false, { Accept: 'application/octet-stream' }) },
    )
    if (!response.ok) {
      throw await parseError(response, 'Artifact download failed')
    }
    return response.blob()
  },

  createProject(input: { name: string; stage: Project['stage'] }) {
    return request<ProjectView>(
      '/projects',
      { method: 'POST', body: JSON.stringify(input) },
      { write: true },
    )
  },

  async uploadSource(projectId: string, file: File) {
    const form = new FormData()
    form.append('file', file)
    const bytes = await file.arrayBuffer()
    const digest = await crypto.subtle.digest('SHA-256', bytes)
    const hex = Array.from(
      new Uint8Array(digest),
      (byte) => byte.toString(16).padStart(2, '0'),
    ).join('')
    const idempotencyKey = `upload-${projectId}-${hex}`

    const response = await fetch(`${BASE}/projects/${encodeURIComponent(projectId)}/imports`, {
      method: 'POST',
      body: form,
      headers: identityHeaders(true, {
        Accept: 'application/json',
        'Idempotency-Key': idempotencyKey,
      }),
    })
    if (!response.ok) {
      throw await parseError(response, 'Upload failed')
    }
    return response.json() as Promise<ImportView>
  },

  retryJob(projectId: string, jobId: string) {
    return request<JobView>(
      `/projects/${encodeURIComponent(projectId)}/jobs/${encodeURIComponent(jobId)}/retry`,
      { method: 'POST' },
      { write: true },
    )
  },

  cancelJob(projectId: string, jobId: string) {
    return request<JobView>(
      `/projects/${encodeURIComponent(projectId)}/jobs/${encodeURIComponent(jobId)}/cancel`,
      { method: 'POST' },
      { write: true },
    )
  },
}
