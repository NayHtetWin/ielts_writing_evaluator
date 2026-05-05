import { Box, Chip, Stack, Typography } from '@mui/material'
import { useEffect, useState } from 'react'

const WARN_SECONDS = 5 * 60

type WritingCountdownTimerProps = {
  startedAt: Date
  totalMinutes: number
  title: string
  ariaLabelPrefix: string
}

function formatMMSS(totalSeconds: number): string {
  const clamped = Math.max(0, totalSeconds)
  const minutes = Math.floor(clamped / 60)
  const seconds = clamped % 60
  return `${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}`
}

export function WritingCountdownTimer({
  startedAt,
  totalMinutes,
  title,
  ariaLabelPrefix,
}: WritingCountdownTimerProps) {
  const totalSeconds = totalMinutes * 60

  const computeRemaining = () => {
    const elapsed = Math.floor((Date.now() - startedAt.getTime()) / 1000)
    return totalSeconds - elapsed
  }

  const [remaining, setRemaining] = useState<number>(computeRemaining)

  useEffect(() => {
    setRemaining(computeRemaining())
    const id = window.setInterval(() => {
      setRemaining(computeRemaining())
    }, 1000)
    return () => {
      window.clearInterval(id)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [startedAt, totalSeconds])

  const isOverrun = remaining <= 0
  const isWarning = remaining > 0 && remaining <= WARN_SECONDS

  const color: 'primary' | 'warning' | 'error' = isOverrun
    ? 'error'
    : isWarning
      ? 'warning'
      : 'primary'

  const label = isOverrun ? 'Time up' : isWarning ? 'Hurry' : 'On track'
  const display = isOverrun ? `+${formatMMSS(-remaining)}` : formatMMSS(remaining)

  return (
    <Box
      sx={{
        px: 2,
        py: 1.25,
        borderRadius: 2,
        border: '1px solid',
        borderColor: 'divider',
        bgcolor: 'background.paper',
      }}
      role="timer"
      aria-live="polite"
      aria-label={`${ariaLabelPrefix}: ${display}`}
    >
      <Stack direction="row" spacing={1.5} alignItems="center">
        <Typography variant="overline" color="text.secondary" fontWeight={700}>
          {title}
        </Typography>
        <Typography
          variant="h6"
          component="span"
          sx={{
            fontVariantNumeric: 'tabular-nums',
            color: (theme) => theme.palette[color].main,
            fontWeight: 700,
            minWidth: 84,
          }}
        >
          {display}
        </Typography>
        <Chip size="small" color={color} variant="outlined" label={label} />
      </Stack>
    </Box>
  )
}
