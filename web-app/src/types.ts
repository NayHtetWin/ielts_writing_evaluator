export type ActiveView = 'chooser' | 'task1' | 'task2' | 'records'

export type AuthMode = 'login' | 'register'

export type TaskType = 'task1' | 'task2'

export type UserRole = 'learner' | 'admin' | 'superadmin'

export type AppUser = {
  id: number
  email: string
  role: UserRole
  created_at?: string
}

export type AdminWritingQuestion = {
  id: number
  task_type: string
  question: string
  is_active: boolean
  created_at: string
  task1_image_url: string | null
  task1_visual_type: string | null
  /** Structured stimulus for Task 1 AI (admin-only); not shown to learners. */
  task1_ai_context?: Record<string, unknown> | unknown[] | null
}

export type AdminQuestionListResponse = {
  items: AdminWritingQuestion[]
  total: number
}

export type AdminGenerateContextResponse = {
  task1_ai_context: Record<string, unknown>
}

export function isAdminRole(role: string): boolean {
  return role === 'admin' || role === 'superadmin'
}

export type AuthSession = {
  token: string
  user: AppUser
}

export type WritingQuestionRecord = {
  id: number
  question_text: string
  task_type: string
  task1_image_url: string | null
  task1_visual_type: string | null
}

export type EvaluationResult = {
  overall_band: number
  criteria: {
    task_response: number
    coherence_cohesion: number
    lexical_resource: number
    grammar_range_accuracy: number
  }
  strengths: string[]
  weaknesses: string[]
  improvements: Array<{
    issue: string
    action: string
    example: string
    explanation: string
  }>
  summary_feedback: string
}

export type HistoryRecord = {
  id: number
  submitted_at: string
  question_text: string
  word_count: number
  overall_band: number | null
  task_type: string
  writing_duration_seconds: number | null
  status: string
}

export type SubmissionDetailRecord = {
  submission: {
    id: number
    submitted_at: string
    word_count: number
    status: string
    essay_text: string
    writing_started_at: string | null
    writing_duration_seconds: number | null
  }
  task2_question: {
    id: number
    question_text: string
    task_type: string
    task1_image_url?: string | null
  }
  evaluation: EvaluationResult & {
    model_name: string
  }
}
