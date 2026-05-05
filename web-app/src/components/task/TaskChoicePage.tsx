import { Box, Button, Card, CardActionArea, CardContent, Chip, Grid, Stack, Typography } from '@mui/material'
import type { TaskType } from '../../types'

type TaskChoicePageProps = {
  onChoose: (task: TaskType) => void
}

export function TaskChoicePage({ onChoose }: TaskChoicePageProps) {
  return (
    <Stack spacing={3} sx={{ maxWidth: 920, mx: 'auto', py: 2 }}>
      <Stack spacing={0.5}>
        <Typography variant="h4" component="h2">
          Choose your task
        </Typography>
        <Typography variant="body1" color="text.secondary">
          Pick the IELTS Writing task you want to practice.
        </Typography>
      </Stack>

      <Grid container spacing={2}>
        <Grid size={{ xs: 12, md: 6 }}>
          <Card elevation={2} sx={{ height: '100%' }}>
            <CardActionArea
              onClick={() => onChoose('task1')}
              sx={{ height: '100%' }}
              aria-label="Practice IELTS Writing Task 1"
            >
              <CardContent sx={{ p: 'clamp(1rem, 2vw, 1.75rem)' }}>
                <Stack spacing={1.5}>
                  <Stack direction="row" justifyContent="space-between" alignItems="center">
                    <Typography variant="overline" color="text.secondary" fontWeight={700}>
                      Academic
                    </Typography>
                    <Chip size="small" color="primary" label="AI feedback" />
                  </Stack>
                  <Typography variant="h5" component="h3">
                    IELTS Task 1
                  </Typography>
                  <Typography variant="body2" color="text.secondary">
                    Describe a chart, table, diagram, or process in at least 150 words. Twenty-minute
                    timer; evaluation uses task instructions plus structured stimulus data.
                  </Typography>
                  <Box>
                    <Button variant="contained" size="small">
                      Start practice
                    </Button>
                  </Box>
                </Stack>
              </CardContent>
            </CardActionArea>
          </Card>
        </Grid>

        <Grid size={{ xs: 12, md: 6 }}>
          <Card elevation={2} sx={{ height: '100%' }}>
            <CardActionArea
              onClick={() => onChoose('task2')}
              sx={{ height: '100%' }}
              aria-label="Practice IELTS Writing Task 2"
            >
              <CardContent sx={{ p: 'clamp(1rem, 2vw, 1.75rem)' }}>
                <Stack spacing={1.5}>
                  <Stack direction="row" justifyContent="space-between" alignItems="center">
                    <Typography variant="overline" color="text.secondary" fontWeight={700}>
                      Essay
                    </Typography>
                    <Chip size="small" color="primary" label="AI feedback" />
                  </Stack>
                  <Typography variant="h5" component="h3">
                    IELTS Task 2
                  </Typography>
                  <Typography variant="body2" color="text.secondary">
                    Write an argumentative essay in at least 250 words. Forty-minute timer,
                    scored by the Ollama evaluator.
                  </Typography>
                  <Box>
                    <Button variant="contained" size="small">
                      Start practice
                    </Button>
                  </Box>
                </Stack>
              </CardContent>
            </CardActionArea>
          </Card>
        </Grid>
      </Grid>
    </Stack>
  )
}
