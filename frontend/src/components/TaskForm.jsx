import { useState } from 'react'
import { TASK_TYPES } from '../constants'

// Used both for adding a task and for editing one (pass `initial` to edit).
export default function TaskForm({ courses, initial, submitLabel, onSubmit, onCancel }) {
  const [title, setTitle] = useState(initial?.title ?? '')
  const [courseId, setCourseId] = useState(String(initial?.course_id ?? courses[0]?.id ?? ''))
  const [taskType, setTaskType] = useState(initial?.task_type ?? 'assignment')
  const [weightage, setWeightage] = useState(initial ? String(initial.weightage) : '')
  const [deadline, setDeadline] = useState(initial?.deadline ?? '')
  const [hours, setHours] = useState(initial?.estimated_hours != null ? String(initial.estimated_hours) : '')
  const [score, setScore] = useState(initial?.score_percent != null ? String(initial.score_percent) : '')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(e) {
    e.preventDefault()
    setError('')
    setBusy(true)
    try {
      await onSubmit({
        title,
        course_id: Number(courseId),
        task_type: taskType,
        weightage: Number(weightage),
        deadline,
        score_percent: score === '' ? null : Number(score),
        estimated_hours: hours === '' ? null : Number(hours),
      })
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="card form-grid" onSubmit={submit}>
      <label className="field span-2">
        <span>Title</span>
        <input value={title} onChange={(e) => setTitle(e.target.value)} maxLength={200} required autoFocus />
      </label>

      <label className="field">
        <span>Course</span>
        <select value={courseId} onChange={(e) => setCourseId(e.target.value)} required>
          {courses.map((c) => (
            <option key={c.id} value={c.id}>
              {c.name} ({c.credits} credits)
            </option>
          ))}
        </select>
      </label>

      <label className="field">
        <span>Type</span>
        <select value={taskType} onChange={(e) => setTaskType(e.target.value)}>
          {TASK_TYPES.map((t) => (
            <option key={t.value} value={t.value}>
              {t.label}
            </option>
          ))}
        </select>
      </label>

      <label className="field">
        <span>Weightage (% of course grade)</span>
        <input
          type="number"
          min="0"
          max="100"
          step="0.5"
          value={weightage}
          onChange={(e) => setWeightage(e.target.value)}
          required
        />
      </label>

      <label className="field">
        <span>Deadline</span>
        <input type="date" value={deadline} onChange={(e) => setDeadline(e.target.value)} required />
      </label>

      <label className="field span-2">
        <span>Hours you need for it (optional)</span>
        <input type="number" min="0.5" max="200" step="0.5" value={hours} onChange={(e) => setHours(e.target.value)} placeholder="Leave empty to use a typical estimate" />
        <small className="muted">The study plan uses this. Without it, a typical value for this kind of task and the course difficulty is used.</small>
      </label>

      <label className="field span-2">
        <span>Score so far (% you got)</span>
        <input
          type="number"
          min="0"
          max="100"
          step="0.5"
          value={score}
          onChange={(e) => setScore(e.target.value)}
          placeholder="Leave empty until it is graded"
        />
        <small className="muted">Entering a score marks the task as finished and updates your course standing.</small>
      </label>

      {error && (
        <p className="alert span-2" role="alert">
          {error}
        </p>
      )}

      <div className="actions span-2">
        <button className="btn btn-primary" disabled={busy}>
          {busy ? 'Saving…' : submitLabel}
        </button>
        <button type="button" className="btn btn-ghost" onClick={onCancel}>
          Cancel
        </button>
      </div>
    </form>
  )
}
