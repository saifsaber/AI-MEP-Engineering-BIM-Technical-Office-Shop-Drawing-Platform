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
  message?: string | null
}

export type ReviewItem = {
  code: string
  severity: 'info' | 'warning' | 'error' | 'blocker'
  title: string
  detail: string
  object_id?: string | null
}

const BASE = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '')

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${BASE}${path}`, {
    ...init,
    headers: {
      Accept: 'application/json',
      'Content-Type': 'application/json',
      ...(init?.headers || {}),
    },
  })

  if (!response.ok) {
    let message = `Request failed with HTTP ${response.status}`
    let code = 'HTTP_ERROR'
    try {
      const body = await response.json()
      message = body.message || body.detail || message
      code = body.code || code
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
  createProject(input: { name: string; stage: Project['stage'] }) {
    return request<Project>('/projects', { method: 'POST', body: JSON.stringify(input) })
  },
  uploadSource(projectId: string, file: File) {
    const form = new FormData()
    form.append('file', file)
    return fetch(`${BASE}/projects/${encodeURIComponent(projectId)}/imports`, {
      method: 'POST',
      body: form,
      headers: { Accept: 'application/json' },
    }).then(async (response) => {
      if (!response.ok) throw { status: response.status, code: 'UPLOAD_FAILED', message: 'Upload failed' } satisfies ApiError
      return response.json() as Promise<Job>
    })
  },
  cancelJob(projectId: string, jobId: string) {
    return request<Job>(`/projects/${encodeURIComponent(projectId)}/jobs/${encodeURIComponent(jobId)}/cancel`, { method: 'POST' })
  },
}
