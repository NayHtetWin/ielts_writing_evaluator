import { WritingCountdownTimer } from './WritingCountdownTimer'

type Task2TimerProps = {
  startedAt: Date
}

export function Task2Timer({ startedAt }: Task2TimerProps) {
  return (
    <WritingCountdownTimer
      startedAt={startedAt}
      totalMinutes={40}
      title="Task 2 timer"
      ariaLabelPrefix="Task 2 countdown"
    />
  )
}
