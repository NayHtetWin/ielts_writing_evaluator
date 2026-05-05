import type { FormEvent } from 'react'
import { Alert, Box, Button, Card, CardContent, Stack, Typography } from '@mui/material'
import { EssayEditorCard } from '../practice/EssayEditorCard'
import { EvaluationResultCard } from '../practice/EvaluationResultCard'
import { WritingCountdownTimer } from '../practice/WritingCountdownTimer'
import { resolveApiAssetUrl } from '../../lib/apiClient'
import type { EvaluationResult, WritingQuestionRecord } from '../../types'

type Task1PracticePageProps = {
  task1Question: WritingQuestionRecord | null
  essay: string
  wordCount: number
  minWords: number
  canSubmit: boolean
  isSubmitting: boolean
  submitError: string
  lastResult: EvaluationResult | null
  writingStartedAt: Date | null
  onEssayChange: (value: string) => void
  onSubmit: (event: FormEvent<HTMLFormElement>) => void
  onBack: () => void
  onLoadQuestion: () => void
}

export function Task1PracticePage({
  task1Question,
  essay,
  wordCount,
  minWords,
  canSubmit,
  isSubmitting,
  submitError,
  lastResult,
  writingStartedAt,
  onEssayChange,
  onSubmit,
  onBack,
  onLoadQuestion,
}: Task1PracticePageProps) {
  const imageSrc = resolveApiAssetUrl(task1Question?.task1_image_url)

  return (
    <Stack spacing={2}>
      <Stack
        direction={{ xs: 'column', md: 'row' }}
        spacing={2}
        alignItems={{ md: 'center' }}
        justifyContent="space-between"
      >
        <Button variant="text" onClick={onBack}>
          Back to tasks
        </Button>
        {writingStartedAt ? (
          <WritingCountdownTimer
            startedAt={writingStartedAt}
            totalMinutes={20}
            title="Task 1 timer"
            ariaLabelPrefix="Task 1 countdown"
          />
        ) : null}
      </Stack>

      <Stack spacing={2} direction={{ xs: 'column', md: 'row' }} alignItems="stretch">
        <Card elevation={2} sx={{ flex: { md: '0 0 42%' } }}>
          <CardContent sx={{ p: 'clamp(1rem, 2vw, 1.5rem)' }}>
            <Stack spacing={2}>
              <Stack direction="row" justifyContent="space-between" alignItems="center" gap={1}>
                <Typography variant="h6">Task 1</Typography>
                <Button variant="outlined" size="small" onClick={onLoadQuestion}>
                  Next Question
                </Button>
              </Stack>
              <Typography variant="body1">
                {task1Question?.question_text ?? 'Loading question...'}
              </Typography>
              {imageSrc ? (
                <Box
                  component="img"
                  src={imageSrc}
                  alt="Task 1 visual stimulus"
                  sx={{
                    width: '100%',
                    maxHeight: 360,
                    objectFit: 'contain',
                    borderRadius: 1,
                    border: '1px solid',
                    borderColor: 'divider',
                    bgcolor: 'background.default',
                  }}
                />
              ) : task1Question ? (
                <Alert severity="warning">This question has no image URL yet.</Alert>
              ) : null}
            </Stack>
          </CardContent>
        </Card>

        <Box sx={{ flex: 1, minWidth: 0 }}>
          <EssayEditorCard
            essay={essay}
            wordCount={wordCount}
            minWords={minWords}
            canSubmit={canSubmit}
            isSubmitting={isSubmitting}
            submitError={submitError}
            onEssayChange={onEssayChange}
            onSubmit={onSubmit}
            title="Your response"
            placeholder="Write a clear overview and describe the main features in connected paragraphs…"
          />
        </Box>
      </Stack>

      {lastResult ? (
        <EvaluationResultCard result={lastResult} taskType="task1" />
      ) : null}
    </Stack>
  )
}
