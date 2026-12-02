import { useState } from 'react'
import { TASK_TYPES } from '../constants'

const blank = () => ({ key: Math.random().toString(36).slice(2), title: '', task_type: 'quiz', weightage: '', deadline: '' })

// Add several graded items for one course in one go (for example the whole grading scheme).
export default function BulkTaskForm({ courses, onSubmit, onCancel }) {
  const [courseId, setCourseId] = useState(String(courses[0]?.id ?? ''))
  const [rows, setRows] = useState([blank(), blank(), blank()])
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const change = (key, field, value) => setRows((rs) => rs.map((r) => (r.key === key ? { ...r, [field]: value } : r)))
  const filled = (r) => r.title.trim() || r.weightage !== '' || r.deadline
  const total = rows.reduce((sum, r) => sum + (Number(r.weightage) || 0), 0)

  async function submit(e) {
    e.preventDefault()
    setError('')
    const used = rows.filter(filled)
    if (used.length === 0) {
      setError('Fill in at least one row.')
      return
    }
    setBusy(true)
    try {
      await onSubmit(
        used.map((r) => ({
          title: r.title,
          course_id: Number(courseId),
          task_type: r.task_type,
          weightage: Number(r.weightage),
          deadline: r.deadline,
        })),
      )
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="card stack" onSubmit={submit}>
      <label className="field">
        <span>Course</span>
        <select value={courseId} onChange={(e) => setCourseId(e.target.value)}>
          {courses.map((c) => (
            <option key={c.id} value={c.id}>
              {c.name}
            </option>
          ))}
        </select>
      </label>

      {rows.map((r, i) => (
        <div className="bulk-row" key={r.key}>
          <input aria-label={`Title ${i + 1}`} placeholder="Title" value={r.title} maxLength={200} onChange={(e) => change(r.key, 'title', e.target.value)} />
          <select aria-label={`Type ${i + 1}`} value={r.task_type} onChange={(e) => change(r.key, 'task_type', e.target.value)}>
            {TASK_TYPES.map((t) => (
              <option key={t.value} value={t.value}>
                {t.label}
              </option>
            ))}
          </select>
          <input aria-label={`Weightage ${i + 1}`} type="number" min="0" max="100" step="0.5" placeholder="Weight %" value={r.weightage} onChange={(e) => change(r.key, 'weightage', e.target.value)} />
          <input aria-label={`Deadline ${i + 1}`} type="date" value={r.deadline} onChange={(e) => change(r.key, 'deadline', e.target.value)} />
        </div>
      ))}

      <div className="actions">
        <button type="button" className="btn btn-ghost" disabled={rows.length >= 30} onClick={() => setRows((rs) => [...rs, blank()])}>
          Add row
        </button>
        <span className="muted small">Total weightage entered: {Number(total.toFixed(2))}%</span>
      </div>

      {error && (
        <p className="alert" role="alert">
          {error}
        </p>
      )}
      <div className="actions">
        <button className="btn btn-primary" disabled={busy}>
          {busy ? 'Saving…' : 'Add all'}
        </button>
        <button type="button" className="btn btn-ghost" onClick={onCancel}>
          Cancel
        </button>
      </div>
    </form>
  )
}
