export const TASK_TYPES = [
  { value: 'assignment', label: 'Assignment' },
  { value: 'quiz', label: 'Quiz' },
  { value: 'midsem', label: 'Mid-sem exam' },
  { value: 'endsem', label: 'End-sem exam' },
  { value: 'project', label: 'Project' },
  { value: 'lab', label: 'Lab' },
  { value: 'other', label: 'Other' },
]

export const typeLabel = (value) => TASK_TYPES.find((t) => t.value === value)?.label ?? value

// Today as YYYY-MM-DD in the user's own time zone (toISOString would use UTC).
export const todayLocal = () => new Date().toLocaleDateString('en-CA')

export function formatDate(iso) {
  return new Date(`${iso}T00:00:00`).toLocaleDateString('en-IN', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  })
}

const fmt = (n) => Number(Number(n).toFixed(2)).toString()

// Turns the numbers from /courses/standing into short sentences for the Courses page.
// Each line has a `tone` ('ok', 'warn', 'bad' or 'plain') that picks its color.
export function standingLines(s) {
  const lines = []
  if (s.graded_weight > 0) {
    lines.push({
      tone: 'plain',
      text: `Graded so far: ${fmt(s.graded_weight)}% of the course. You earned ${fmt(s.earned)} points (average ${fmt(s.current_average)}%).`,
    })
  } else {
    lines.push({ tone: 'plain', text: 'Nothing graded yet.' })
  }

  const target = s.target_percent
  if (s.status === 'secured') {
    lines.push({ tone: 'ok', text: `Your target of ${fmt(target)}% is already secured.` })
  } else if (s.status === 'reachable') {
    lines.push({
      tone: 'warn',
      text: `To reach ${fmt(target)}% you need ${fmt(s.required_on_remaining)}% on the remaining ${fmt(s.remaining_weight)}%.`,
    })
  } else if (s.status === 'unreachable') {
    lines.push({
      tone: 'bad',
      text: `Your target of ${fmt(target)}% is out of reach: you would need ${fmt(s.required_on_remaining)}% on the remaining ${fmt(s.remaining_weight)}%.`,
    })
  } else if (s.status === 'missed') {
    lines.push({ tone: 'bad', text: `Your target of ${fmt(target)}% can no longer be reached: all the marks are graded.` })
  }
  if (s.warning) lines.push({ tone: 'warn', text: s.warning })
  return lines
}

export { fmt }

// 90 -> "1h 30m"
export function minutesText(m) {
  const h = Math.floor(m / 60)
  const rest = m % 60
  if (h && rest) return `${h}h ${rest}m`
  return h ? `${h}h` : `${rest}m`
}

export const hoursText = (h) => `${Number(Number(h).toFixed(1))}h`
