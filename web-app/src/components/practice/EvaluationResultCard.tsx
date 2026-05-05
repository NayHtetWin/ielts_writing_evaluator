import {
  Card,
  CardContent,
  Chip,
  Divider,
  Grid,
  List,
  ListItem,
  ListItemText,
  Stack,
  Typography,
} from '@mui/material'
import type { EvaluationResult } from '../../types'

type EvaluationResultCardProps = {
  result: EvaluationResult
  taskType?: 'task1' | 'task2'
}

export function EvaluationResultCard({ result, taskType = 'task2' }: EvaluationResultCardProps) {
  const taskCriterion =
    taskType === 'task1' ? 'Task Achievement' : 'Task Response'
  return (
    <Card elevation={2}>
      <CardContent sx={{ p: 'clamp(1rem, 2vw, 1.5rem)' }}>
        <Stack spacing={2.25}>
          <Stack direction={{ xs: 'column', sm: 'row' }} justifyContent="space-between" alignItems={{ sm: 'center' }} gap={1}>
            <Typography variant="h4">Evaluation</Typography>
            <Chip
              color="primary"
              variant="filled"
              label={`Overall Band ${result.overall_band.toFixed(1)}`}
              sx={{ fontSize: '0.98rem', fontWeight: 600, px: 0.5 }}
            />
          </Stack>

          <Grid container spacing={1.5}>
            <Grid size={{ xs: 12, sm: 6, lg: 3 }}>
              <ScoreChip label={taskCriterion} value={result.criteria.task_response} />
            </Grid>
            <Grid size={{ xs: 12, sm: 6, lg: 3 }}>
              <ScoreChip label="Coherence" value={result.criteria.coherence_cohesion} />
            </Grid>
            <Grid size={{ xs: 12, sm: 6, lg: 3 }}>
              <ScoreChip label="Lexical" value={result.criteria.lexical_resource} />
            </Grid>
            <Grid size={{ xs: 12, sm: 6, lg: 3 }}>
              <ScoreChip label="Grammar" value={result.criteria.grammar_range_accuracy} />
            </Grid>
          </Grid>

          <Typography variant="body1" color="text.secondary">
            {result.summary_feedback}
          </Typography>

          <Grid container spacing={2}>
            <Grid size={{ xs: 12, md: 6 }}>
              <FeedbackList title="Strengths" items={result.strengths} />
            </Grid>
            <Grid size={{ xs: 12, md: 6 }}>
              <FeedbackList title="Needs Work" items={result.weaknesses} />
            </Grid>
          </Grid>

          <Divider />

          <Stack spacing={1.2}>
            <Typography variant="h4">Improvement Examples</Typography>
            <List disablePadding>
              {result.improvements.map((item) => (
                <ListItem
                  key={`${item.issue}-${item.example}`}
                  sx={{
                    display: 'block',
                    px: 0,
                    py: 1.2,
                    borderBottom: '1px solid',
                    borderColor: 'divider',
                  }}
                >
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
        </Stack>
      </CardContent>
    </Card>
  )
}

type ScoreChipProps = {
  label: string
  value: number
}

function ScoreChip({ label, value }: ScoreChipProps) {
  return (
    <Stack
      spacing={0.35}
      sx={{
        p: 1.2,
        minHeight: 84,
        border: '1px solid',
        borderColor: 'divider',
        borderRadius: 1,
        bgcolor: 'background.default',
        alignItems: 'center',
        justifyContent: 'center',
        textAlign: 'center',
      }}
    >
      <Typography variant="body2" color="text.secondary">
        {label}
      </Typography>
      <Typography variant="body1" fontWeight={600}>
        {value.toFixed(1)}
      </Typography>
    </Stack>
  )
}

type FeedbackListProps = {
  title: string
  items: string[]
}

function FeedbackList({ title, items }: FeedbackListProps) {
  return (
    <Stack spacing={1} sx={{ p: 1.2, border: '1px solid', borderColor: 'divider', borderRadius: 1 }}>
      <Typography variant="h6">{title}</Typography>
      <List dense sx={{ py: 0 }}>
        {items.map((item) => (
          <ListItem key={`${title}-${item}`} sx={{ px: 0 }}>
            <ListItemText primary={item} primaryTypographyProps={{ variant: 'body2' }} />
          </ListItem>
        ))}
      </List>
    </Stack>
  )
}
