import { Button, Card, CardContent, Stack, Typography } from '@mui/material'
import type { WritingQuestionRecord } from '../../types'

type PromptPanelProps = {
  task2Question: WritingQuestionRecord | null
  onLoadTask2Question: () => void
}

export function PromptPanel({ task2Question, onLoadTask2Question }: PromptPanelProps) {
  return (
    <Card elevation={2}>
      <CardContent sx={{ p: 'clamp(1rem, 2vw, 1.5rem)' }}>
        <Stack spacing={2}>
          <Stack direction="row" justifyContent="space-between" alignItems="center" gap={1.5}>
            <Typography variant="h6">Task 2 Question</Typography>
            <Button variant="outlined" onClick={onLoadTask2Question}>
              Next Question
            </Button>
          </Stack>
          <Typography variant="body1">{task2Question?.question_text ?? 'Loading question...'}</Typography>
        </Stack>
      </CardContent>
    </Card>
  )
}
