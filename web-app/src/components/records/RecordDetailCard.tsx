import { Box, Button, Card, CardContent, Chip, Divider, Grid, List, ListItem, Stack, Typography } from '@mui/material'
import { resolveApiAssetUrl } from '../../lib/apiClient'
import type { SubmissionDetailRecord } from '../../types'

type RecordDetailCardProps = {
  detail: SubmissionDetailRecord
  onBack: () => void
}

function formatDuration(seconds: number | null | undefined): string | null {
  if (seconds === null || seconds === undefined) return null
  const mins = Math.floor(seconds / 60)
  const secs = seconds % 60
  return `${mins}:${String(secs).padStart(2, '0')}`
}

export function RecordDetailCard({ detail, onBack }: RecordDetailCardProps) {
  const taskType = detail.task2_question.task_type
  const taskLabel = taskType === 'task1' ? 'Task 1' : taskType === 'task2' ? 'Task 2' : taskType
  const taskCriterionLabel =
    taskType === 'task1' ? 'Task Achievement' : 'Task Response'
  const duration = formatDuration(detail.submission.writing_duration_seconds)
  const stimulusSrc = resolveApiAssetUrl(detail.task2_question.task1_image_url)

  return (
    <Card elevation={2}>
      <CardContent sx={{ p: 'clamp(1rem, 2vw, 1.5rem)' }}>
        <Stack spacing={2}>
          <Stack direction={{ xs: 'column', sm: 'row' }} justifyContent="space-between" gap={1}>
            <Typography variant="h6">Record Detail</Typography>
            <Button variant="outlined" onClick={onBack}>
              Back to Records
            </Button>
          </Stack>

          <Stack spacing={0.5}>
            <Typography variant="body2" color="text.secondary">
              {taskLabel} Question
            </Typography>
            <Typography variant="body1">{detail.task2_question.question_text}</Typography>
            {stimulusSrc ? (
              <Box
                component="img"
                src={stimulusSrc}
                alt="Task 1 stimulus"
                sx={{
                  mt: 1,
                  maxWidth: '100%',
                  maxHeight: 280,
                  objectFit: 'contain',
                  borderRadius: 1,
                  border: '1px solid',
                  borderColor: 'divider',
                }}
              />
            ) : null}
          </Stack>

          <Grid container spacing={1.5}>
            <Grid size={{ xs: 6, md: 3 }}>
              <Chip color="primary" label={taskLabel} />
            </Grid>
            <Grid size={{ xs: 6, md: 3 }}>
              <Chip label={`Band ${detail.evaluation.overall_band.toFixed(1)}`} />
            </Grid>
            <Grid size={{ xs: 6, md: 3 }}>
              <Chip variant="outlined" label={`${detail.submission.word_count} words`} />
            </Grid>
            <Grid size={{ xs: 6, md: 3 }}>
              <Chip variant="outlined" label={`Status: ${detail.submission.status}`} />
            </Grid>
            {duration ? (
              <Grid size={{ xs: 6, md: 3 }}>
                <Chip variant="outlined" label={`Duration: ${duration}`} />
              </Grid>
            ) : null}
          </Grid>

          <Typography variant="body2" color="text.secondary">
            Submitted: {new Date(detail.submission.submitted_at).toLocaleString()}
          </Typography>

          <Divider />

          <Stack spacing={0.75}>
            <Typography variant="h6">Your Answer</Typography>
            <Typography variant="body1" sx={{ whiteSpace: 'pre-wrap' }}>
              {detail.submission.essay_text}
            </Typography>
          </Stack>

          <Divider />

          <Stack spacing={0.75}>
            <Typography variant="h6">Scores</Typography>
            <Typography variant="body2">
              {taskCriterionLabel}: {detail.evaluation.criteria.task_response.toFixed(1)}
            </Typography>
            <Typography variant="body2">Coherence and Cohesion: {detail.evaluation.criteria.coherence_cohesion.toFixed(1)}</Typography>
            <Typography variant="body2">Lexical Resource: {detail.evaluation.criteria.lexical_resource.toFixed(1)}</Typography>
            <Typography variant="body2">Grammar Range and Accuracy: {detail.evaluation.criteria.grammar_range_accuracy.toFixed(1)}</Typography>
          </Stack>

          <Divider />

          <Grid container spacing={2}>
            <Grid size={{ xs: 12, md: 6 }}>
              <Stack spacing={0.6}>
                <Typography variant="h6">Strengths</Typography>
                <List dense disablePadding>
                  {detail.evaluation.strengths.map((item) => (
                    <ListItem key={`s-${item}`} sx={{ px: 0 }}>
                      <Typography variant="body2">{item}</Typography>
                    </ListItem>
                  ))}
                </List>
              </Stack>
            </Grid>
            <Grid size={{ xs: 12, md: 6 }}>
              <Stack spacing={0.6}>
                <Typography variant="h6">Needs Work</Typography>
                <List dense disablePadding>
                  {detail.evaluation.weaknesses.map((item) => (
                    <ListItem key={`w-${item}`} sx={{ px: 0 }}>
                      <Typography variant="body2">{item}</Typography>
                    </ListItem>
                  ))}
                </List>
              </Stack>
            </Grid>
          </Grid>

          <Stack spacing={0.75}>
            <Typography variant="h6">Improvement Examples</Typography>
            <List disablePadding>
              {detail.evaluation.improvements.map((item) => (
                <ListItem key={`${item.issue}-${item.example}`} sx={{ px: 0, display: 'block', py: 0.75 }}>
                  <Typography variant="body2">
                    <strong>Issue:</strong> {item.issue}
                  </Typography>
                  <Typography variant="body2">
                    <strong>Action:</strong> {item.action}
                  </Typography>
                  <Typography variant="body2">
                    <strong>Example:</strong> {item.example}
                  </Typography>
                  <Typography variant="body2" color="text.secondary">
                    <strong>Why:</strong> {item.explanation}
                  </Typography>
                </ListItem>
              ))}
            </List>
          </Stack>

          <Stack spacing={0.5}>
            <Typography variant="h6">Summary Feedback</Typography>
            <Typography variant="body1">{detail.evaluation.summary_feedback}</Typography>
          </Stack>
        </Stack>
      </CardContent>
    </Card>
  )
}
