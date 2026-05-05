import { sessionStore } from './session'
import type {
  AdminGenerateContextResponse,
  AdminQuestionListResponse,
  AdminWritingQuestion,
  AppUser,
  AuthSession,
  EvaluationResult,
  HistoryRecord,
  SubmissionDetailRecord,
  WritingQuestionRecord,
} from '../types'

export const API_BASE_URL =
  (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, '') ??
  'http://localhost:8000'

export function resolveApiAssetUrl(path: string | null | undefined): string | null {
  if (!path) return null
  if (path.startsWith('http://') || path.startsWith('https://')) return path
  return `${API_BASE_URL}${path.startsWith('/') ? path : `/${path}`}`
}

type RawTokenResponse = {
  access_token: string
  token_type: string
  user: AppUser
}

type SubmissionResponse = {
  submission: {
    id: number
    submitted_at: string
    word_count: number
    status: string
  }
  evaluation: EvaluationResult
}

export class ApiError extends Error {
  readonly status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = sessionStore.getToken()
  const headers = new Headers(init.headers)
  headers.set('Accept', 'application/json')
  const isFormData = typeof FormData !== 'undefined' && init.body instanceof FormData
  if (!isFormData && init.body != null && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }
  if (token) {
    headers.set('Authorization', `Bearer ${token}`)
  }

  const response = await fetch(`${API_BASE_URL}${path}`, { ...init, headers })

  if (response.status === 204) {
    return undefined as T
  }

  const text = await response.text()
  const payload = text ? safeJsonParse(text) : null

  if (!response.ok) {
    if (response.status === 401 && token) {
      sessionStore.clear()
    }
    const message =
      (payload && typeof payload === 'object' && 'detail' in payload && typeof payload.detail === 'string'
        ? payload.detail
        : undefined) ??
      (typeof payload === 'string' ? payload : undefined) ??
      `Request failed with status ${response.status}`
    throw new ApiError(response.status, message)
  }

  return payload as T
}

function safeJsonParse(text: string): unknown {
  try {
    return JSON.parse(text)
  } catch {
    return text
  }
}

function adoptToken(data: RawTokenResponse): AuthSession {
  const session: AuthSession = { token: data.access_token, user: data.user }
  sessionStore.set(session)
  return session
}

export const api = {
  async register(email: string, password: string): Promise<AuthSession> {
    const data = await request<RawTokenResponse>('/auth/register', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    })
    return adoptToken(data)
  },

  async login(email: string, password: string): Promise<AuthSession> {
    const data = await request<RawTokenResponse>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    })
    return adoptToken(data)
  },

  async me(): Promise<AppUser> {
    return request<AppUser>('/auth/me')
  },

  async getRandomWritingQuestion(taskType: 'task1' | 'task2'): Promise<WritingQuestionRecord> {
    return request<WritingQuestionRecord>(`/task2-questions/random?task_type=${taskType}`)
  },

  async submitEssay(input: {
    question_id: number
    essay_text: string
    writing_started_at?: string
  }): Promise<SubmissionResponse> {
    return request<SubmissionResponse>('/submissions', {
      method: 'POST',
      body: JSON.stringify(input),
    })
  },

  async getHistory(): Promise<HistoryRecord[]> {
    return request<HistoryRecord[]>('/submissions')
  },

  async getSubmissionDetail(id: number): Promise<SubmissionDetailRecord> {
    return request<SubmissionDetailRecord>(`/submissions/${id}`)
  },

  async listAdminQuestions(params?: {
    task_type?: string
    is_active?: boolean
    skip?: number
    limit?: number
  }): Promise<AdminQuestionListResponse> {
    const q = new URLSearchParams()
    if (params?.task_type) q.set('task_type', params.task_type)
    if (params?.is_active !== undefined) q.set('is_active', String(params.is_active))
    if (params?.skip !== undefined) q.set('skip', String(params.skip))
    if (params?.limit !== undefined) q.set('limit', String(params.limit))
    const qs = q.toString()
    return request<AdminQuestionListResponse>(`/admin/questions${qs ? `?${qs}` : ''}`)
  },

  async createAdminQuestionTask2(input: {
    task_type: 'task2'
    question: string
    is_active?: boolean
  }): Promise<AdminWritingQuestion> {
    return request<AdminWritingQuestion>('/admin/questions', {
      method: 'POST',
      body: JSON.stringify({
        task_type: 'task2',
        question: input.question,
        is_active: input.is_active ?? true,
      }),
    })
  },

  async createAdminQuestionTask1(input: {
    description: string
    image: File
    is_active?: boolean
    /** Raw JSON string (object/array); optional */
    task1AiContextJson?: string
  }): Promise<AdminWritingQuestion> {
    const fd = new FormData()
    fd.append('task_type', 'task1')
    fd.append('description', input.description)
    fd.append('is_active', String(input.is_active ?? true))
    fd.append('image', input.image)
    const raw = input.task1AiContextJson?.trim()
    if (raw) {
      fd.append('task1_ai_context', raw)
    }
    return request<AdminWritingQuestion>('/admin/questions', { method: 'POST', body: fd })
  },

  async getAdminQuestion(id: number): Promise<AdminWritingQuestion> {
    return request<AdminWritingQuestion>(`/admin/questions/${id}`)
  },

  async patchAdminQuestionJson(
    id: number,
    patch: { question?: string; is_active?: boolean; task1_ai_context?: unknown | null },
  ): Promise<AdminWritingQuestion> {
    return request<AdminWritingQuestion>(`/admin/questions/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(patch),
    })
  },

  async patchAdminQuestionMultipart(
    id: number,
    fields: {
      description?: string
      is_active?: boolean
      image?: File
      /** Send only when updating; raw JSON string */
      task1AiContextJson?: string
    },
  ): Promise<AdminWritingQuestion> {
    const fd = new FormData()
    if (fields.description !== undefined) fd.append('description', fields.description)
    if (fields.is_active !== undefined) fd.append('is_active', String(fields.is_active))
    if (fields.image) fd.append('image', fields.image)
    if (fields.task1AiContextJson !== undefined) {
      fd.append('task1_ai_context', fields.task1AiContextJson)
    }
    return request<AdminWritingQuestion>(`/admin/questions/${id}`, { method: 'PATCH', body: fd })
  },

  async generateAdminTask1Context(input: {
    image: File
    description?: string
  }): Promise<AdminGenerateContextResponse> {
    const fd = new FormData()
    fd.append('image', input.image)
    const desc = input.description?.trim()
    if (desc) fd.append('description', desc)
    return request<AdminGenerateContextResponse>('/admin/questions/generate-context', {
      method: 'POST',
      body: fd,
    })
  },

  async deleteAdminQuestion(id: number): Promise<void> {
    await request<void>(`/admin/questions/${id}`, { method: 'DELETE' })
  },

  logout(): void {
    sessionStore.clear()
  },
}
