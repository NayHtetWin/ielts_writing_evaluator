import { useEffect, useMemo, useState } from 'react'
import type { FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { Alert, Button, Grid, Snackbar, Stack } from '@mui/material'
import { AuthCard } from './components/auth/AuthCard'
import { AppShell } from './components/layout/AppShell'
import { EssayEditorCard } from './components/practice/EssayEditorCard'
import { EvaluationResultCard } from './components/practice/EvaluationResultCard'
import { PromptPanel } from './components/practice/PromptPanel'
import { Task2Timer } from './components/practice/Task2Timer'
import { RecordDetailCard } from './components/records/RecordDetailCard'
import { RecordsListCard } from './components/records/RecordsListCard'
import { TaskChoicePage } from './components/task/TaskChoicePage'
import { Task1PracticePage } from './components/task/Task1PracticePage'
import { ApiError, api } from './lib/apiClient'
import { sessionStore } from './lib/session'
import {
  type ActiveView,
  type AuthSession,
  type EvaluationResult,
  type HistoryRecord,
  type SubmissionDetailRecord,
  type TaskType,
  type WritingQuestionRecord,
  isAdminRole,
} from './types'

const MIN_WORDS_TASK1 = 100
const MIN_WORDS_TASK2 = 100

type Toast = { severity: 'success' | 'info' | 'error'; message: string }

const countWords = (text: string): number => {
  if (!text.trim()) return 0
  return text.trim().split(/\s+/).length
}

export default function LearnerApp() {
  const navigate = useNavigate()
  const [session, setSession] = useState<AuthSession | null>(() => sessionStore.get())
  const [authMode, setAuthMode] = useState<'login' | 'register'>('login')
  const [authEmail, setAuthEmail] = useState('')
  const [authPassword, setAuthPassword] = useState('')
  const [authLoading, setAuthLoading] = useState(false)
  const [authMessage, setAuthMessage] = useState('')
  const [activeView, setActiveView] = useState<ActiveView>('chooser')

  const [task2Question, setTask2Question] = useState<WritingQuestionRecord | null>(null)
  const [task1Question, setTask1Question] = useState<WritingQuestionRecord | null>(null)
  const [essay, setEssay] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [submitError, setSubmitError] = useState('')
  const [lastResult, setLastResult] = useState<EvaluationResult | null>(null)
  const [writingStartedAt, setWritingStartedAt] = useState<Date | null>(null)

  const [historyLoading, setHistoryLoading] = useState(false)
  const [historyError, setHistoryError] = useState('')
  const [historyRecords, setHistoryRecords] = useState<HistoryRecord[]>([])
  const [recordsView, setRecordsView] = useState<'list' | 'detail'>('list')
  const [selectedRecord, setSelectedRecord] = useState<SubmissionDetailRecord | null>(null)
  const [detailLoading, setDetailLoading] = useState(false)
  const [detailError, setDetailError] = useState('')

  const [toast, setToast] = useState<Toast | null>(null)

  const wordCount = useMemo(() => countWords(essay), [essay])
  const minWordsActive =
    activeView === 'task1' ? MIN_WORDS_TASK1 : activeView === 'task2' ? MIN_WORDS_TASK2 : MIN_WORDS_TASK2
  const activeQuestion =
    activeView === 'task1' ? task1Question : activeView === 'task2' ? task2Question : null
  const canSubmit =
    wordCount >= minWordsActive && Boolean(activeQuestion) && !isSubmitting

  useEffect(() => {
    const unsubscribe = sessionStore.subscribe((next) => {
      setSession(next)
      if (!next) {
        setEssay('')
        setLastResult(null)
        setTask2Question(null)
        setTask1Question(null)
        setHistoryRecords([])
        setSelectedRecord(null)
        setRecordsView('list')
        setActiveView('chooser')
        setWritingStartedAt(null)
      }
    })
    return () => {
      unsubscribe()
    }
  }, [])

  useEffect(() => {
    if (session && activeView === 'task2' && !task2Question) {
      void loadTask2Question()
    }
  }, [session, activeView, task2Question])

  useEffect(() => {
    if (session && activeView === 'task1' && !task1Question) {
      void loadTask1Question()
    }
  }, [session, activeView, task1Question])

  async function loadTask2Question() {
    try {
      const next = await api.getRandomWritingQuestion('task2')
      setTask2Question(next)
    } catch (error) {
      const message = error instanceof Error ? error.message : 'Unable to load question.'
      setSubmitError(message)
    }
  }

  async function loadTask1Question() {
    try {
      const next = await api.getRandomWritingQuestion('task1')
      setTask1Question(next)
    } catch (error) {
      const message = error instanceof Error ? error.message : 'Unable to load question.'
      setSubmitError(message)
    }
  }

  async function loadHistory() {
    setHistoryLoading(true)
    setHistoryError('')
    try {
      const records = await api.getHistory()
      setHistoryRecords(records)
    } catch (error) {
      setHistoryError(error instanceof Error ? error.message : 'Unable to load history.')
    } finally {
      setHistoryLoading(false)
    }
  }

  async function loadRecordDetail(recordId: number) {
    setDetailLoading(true)
    setDetailError('')
    try {
      const detail = await api.getSubmissionDetail(recordId)
      setSelectedRecord(detail)
      setRecordsView('detail')
    } catch (error) {
      const message = error instanceof Error ? error.message : 'Unable to load record detail.'
      setDetailError(message)
    } finally {
      setDetailLoading(false)
    }
  }

  const handleAuthSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setAuthMessage('')
    setAuthLoading(true)
    try {
      if (authMode === 'register') {
        await api.register(authEmail.trim(), authPassword)
        setToast({ severity: 'success', message: 'Account created. Welcome!' })
      } else {
        const nextSession = await api.login(authEmail.trim(), authPassword)
        setToast({ severity: 'success', message: 'Signed in successfully.' })
        if (isAdminRole(nextSession.user.role)) {
          navigate('/admin', { replace: true })
        }
      }
    } catch (error) {
      const message =
        error instanceof ApiError
          ? error.message
          : error instanceof Error
            ? error.message
            : 'Authentication failed.'
      setAuthMessage(message)
    } finally {
      setAuthLoading(false)
    }
  }

  const handleLogout = () => {
    api.logout()
    setToast({ severity: 'success', message: 'Signed out.' })
  }

  const handleSubmitEssay = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setSubmitError('')
    setLastResult(null)

    const q = activeView === 'task1' ? task1Question : task2Question
    if (!q) {
      setSubmitError('No question is loaded. Please try getting a new question.')
      return
    }
    if (!session) {
      setSubmitError('You must be logged in to submit an essay.')
      return
    }
    if (wordCount < minWordsActive) {
      setSubmitError(`Your response must be at least ${minWordsActive} words.`)
      return
    }

    setIsSubmitting(true)
    try {
      const result = await api.submitEssay({
        question_id: q.id,
        essay_text: essay.trim(),
        writing_started_at: writingStartedAt?.toISOString(),
      })
      setLastResult(result.evaluation)
      setEssay('')
      setWritingStartedAt(null)
    } catch (error) {
      const message =
        error instanceof ApiError
          ? error.message
          : error instanceof Error
            ? error.message
            : 'Evaluation failed. Please try again.'
      setSubmitError(message)
    } finally {
      setIsSubmitting(false)
    }
  }

  const handleChooseTask = (task: TaskType) => {
    setSubmitError('')
    setLastResult(null)
    setEssay('')
    if (task === 'task2') {
      setTask1Question(null)
      setWritingStartedAt(new Date())
      setActiveView('task2')
    } else {
      setTask2Question(null)
      setWritingStartedAt(new Date())
      setActiveView('task1')
    }
  }

  const handleBackToChooser = () => {
    setActiveView('chooser')
    setWritingStartedAt(null)
    setTask1Question(null)
    setTask2Question(null)
    setEssay('')
    setLastResult(null)
    setSubmitError('')
  }

  const handleViewChange = (view: ActiveView) => {
    setActiveView(view)
    if (view === 'records') {
      setRecordsView('list')
      setSelectedRecord(null)
      void loadHistory()
    } else if (view === 'task2') {
      if (!writingStartedAt) {
        setWritingStartedAt(new Date())
      }
    } else {
      setWritingStartedAt(null)
    }
  }

  const handleToastClose = (_event?: unknown, reason?: string) => {
    if (reason === 'clickaway') return
    setToast(null)
  }

  const showAdminLink = Boolean(session && isAdminRole(session.user.role))

  return (
    <>
      {session ? (
        <AppShell
          activeView={activeView}
          onViewChange={handleViewChange}
          onLogout={handleLogout}
          showAdminLink={showAdminLink}
        >
          {activeView === 'chooser' ? (
            <TaskChoicePage onChoose={handleChooseTask} />
          ) : activeView === 'task1' ? (
            <Task1PracticePage
              task1Question={task1Question}
              essay={essay}
              wordCount={wordCount}
              minWords={MIN_WORDS_TASK1}
              canSubmit={canSubmit}
              isSubmitting={isSubmitting}
              submitError={submitError}
              lastResult={lastResult}
              writingStartedAt={writingStartedAt}
              onEssayChange={setEssay}
              onSubmit={handleSubmitEssay}
              onBack={handleBackToChooser}
              onLoadQuestion={() => {
                setTask1Question(null)
                setWritingStartedAt(new Date())
                void loadTask1Question()
              }}
            />
          ) : activeView === 'task2' ? (
            <Stack spacing={2}>
              <Stack
                direction={{ xs: 'column', md: 'row' }}
                spacing={2}
                alignItems={{ md: 'center' }}
                justifyContent="space-between"
              >
                <Button variant="text" onClick={handleBackToChooser}>
                  Back to tasks
                </Button>
                {writingStartedAt ? <Task2Timer startedAt={writingStartedAt} /> : null}
              </Stack>
              <Grid container spacing={{ xs: 2, md: 2.5 }}>
                <Grid size={{ xs: 12, md: 4 }}>
                  <PromptPanel
                    task2Question={task2Question}
                    onLoadTask2Question={() => {
                      setWritingStartedAt(new Date())
                      void loadTask2Question()
                    }}
                  />
                </Grid>
                <Grid size={{ xs: 12, md: 8 }}>
                  <EssayEditorCard
                    essay={essay}
                    wordCount={wordCount}
                    minWords={MIN_WORDS_TASK2}
                    canSubmit={canSubmit}
                    isSubmitting={isSubmitting}
                    submitError={submitError}
                    onEssayChange={setEssay}
                    onSubmit={handleSubmitEssay}
                  />
                </Grid>
                {lastResult ? (
                  <Grid size={{ xs: 12 }}>
                    <EvaluationResultCard result={lastResult} taskType="task2" />
                  </Grid>
                ) : null}
              </Grid>
            </Stack>
          ) : (
            <Stack spacing={2}>
              {recordsView === 'list' ? (
                <RecordsListCard
                  historyLoading={historyLoading}
                  historyError={historyError}
                  historyRecords={historyRecords}
                  onSelectRecord={(id) => void loadRecordDetail(id)}
                />
              ) : null}
              {detailLoading ? <Alert severity="info">Loading record detail...</Alert> : null}
              {detailError ? <Alert severity="error">{detailError}</Alert> : null}
              {recordsView === 'detail' && selectedRecord ? (
                <RecordDetailCard
                  detail={selectedRecord}
                  onBack={() => {
                    setRecordsView('list')
                    setDetailError('')
                  }}
                />
              ) : null}
            </Stack>
          )}
        </AppShell>
      ) : (
        <AuthCard
          authMode={authMode}
          authEmail={authEmail}
          authPassword={authPassword}
          authLoading={authLoading}
          authMessage={authMessage}
          onSubmit={handleAuthSubmit}
          onEmailChange={setAuthEmail}
          onPasswordChange={setAuthPassword}
          onToggleAuthMode={() =>
            setAuthMode((currentMode) => (currentMode === 'login' ? 'register' : 'login'))
          }
        />
      )}
      <Snackbar
        open={Boolean(toast)}
        autoHideDuration={3500}
        onClose={handleToastClose}
        anchorOrigin={{ vertical: 'bottom', horizontal: 'center' }}
      >
        {toast ? (
          <Alert
            onClose={() => setToast(null)}
            severity={toast.severity}
            variant="filled"
            sx={{ width: '100%' }}
          >
            {toast.message}
          </Alert>
        ) : undefined}
      </Snackbar>
    </>
  )
}
