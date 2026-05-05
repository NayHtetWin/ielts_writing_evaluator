import { Alert, Box, Button, Card, CardContent, LinearProgress, Stack, TextField, Typography } from '@mui/material'
import type { FormEvent } from 'react'

type EssayEditorCardProps = {
  essay: string
  wordCount: number
  minWords: number
  canSubmit: boolean
  isSubmitting: boolean
  submitError: string
  onEssayChange: (value: string) => void
  onSubmit: (event: FormEvent<HTMLFormElement>) => void
  title?: string
  placeholder?: string
}

export function EssayEditorCard({
  essay,
  wordCount,
  minWords,
  canSubmit,
  isSubmitting,
  submitError,
  onEssayChange,
  onSubmit,
  title = 'Your Essay',
  placeholder = 'Write your response here...',
}: EssayEditorCardProps) {
  const progress = Math.min(100, (wordCount / minWords) * 100)
  const ready = wordCount >= minWords

  return (
    <Card elevation={2}>
      <CardContent sx={{ p: 'clamp(1rem, 2vw, 1.5rem)' }}>
        <Stack component="form" spacing={2} onSubmit={onSubmit}>
          <Typography variant="h6">{title}</Typography>
          <TextField
            multiline
            minRows={12}
            value={essay}
            onChange={(event) => onEssayChange(event.target.value)}
            placeholder={placeholder}
            fullWidth
          />

          <Box>
            <Stack direction="row" justifyContent="space-between" alignItems="center" mb={1}>
              <Typography variant="body2" color={ready ? 'success.main' : 'warning.main'} fontWeight={600}>
                {wordCount} words ({minWords}+ required)
              </Typography>
            </Stack>
            <LinearProgress
              variant="determinate"
              value={progress}
              aria-label="Essay word target progress"
              sx={{ height: 8, borderRadius: 99 }}
            />
          </Box>

          <Button type="submit" variant="contained" size="large" disabled={!canSubmit}>
            {isSubmitting ? 'Evaluating...' : 'Submit for evaluation'}
          </Button>

          {isSubmitting ? <LinearProgress aria-label="Submitting essay" /> : null}

          {submitError ? <Alert severity="error">{submitError}</Alert> : null}
        </Stack>
      </CardContent>
    </Card>
  )
}
