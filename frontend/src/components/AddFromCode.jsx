import { useState } from 'react'
import { api } from '../api'
import { formatDate, typeLabel } from '../constants'

// A classmate shared a task: type the code, check it, pick which of your courses it belongs to.
export default function AddFromCode({ courses, onDone, onCancel }) {
  const [code, setCode] = useState('')
  const [found, setFound] = useState(null)
  const [courseId, setCourseId] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function look(e) {
    e.preventDefault()
    setError('')
    setBusy(true)
    try {
      const shared = await api.previewShared(code)
      setFound(shared)
      const same = courses.find((c) => c.name.toLowerCase() === shared.course_name.toLowerCase())
      setCourseId(String((same ?? courses[0])?.id ?? ''))
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  async function add() {
    setError('')
    setBusy(true)
    try {
      await api.addShared(code, Number(courseId))
      await onDone()
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="card stack">
      <h2>Add from a code</h2>
      {!found ? (
        <form className="inline-form" onSubmit={look}>
          <label className="field grow">
            <span>Share code</span>
            <input value={code} onChange={(e) => setCode(e.target.value.toUpperCase())} maxLength={12} placeholder="For example K7M2QX9A" required autoFocus />
          </label>
          <button className="btn btn-primary" disabled={busy || !code.trim()}>
            {busy ? 'Looking…' : 'Find'}
          </button>
          <button type="button" className="btn btn-ghost" onClick={onCancel}>
            Cancel
          </button>
        </form>
      ) : (
        <>
          <p>
            <strong>{found.title}</strong> <span className="tag">{typeLabel(found.task_type)}</span>
            <br />
            <span className="muted small">
              {found.course_name} · {found.weightage}% of grade · due {formatDate(found.deadline)}
            </span>
          </p>
          <label className="field">
            <span>Add it to my course</span>
            <select value={courseId} onChange={(e) => setCourseId(e.target.value)}>
              {courses.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
          </label>
          <div className="actions">
            <button className="btn btn-primary" onClick={add} disabled={busy || !courseId}>
              {busy ? 'Adding…' : 'Add to my tasks'}
            </button>
            <button className="btn btn-ghost" onClick={() => setFound(null)}>
              Use another code
            </button>
          </div>
        </>
      )}
      {error && (
        <p className="alert" role="alert">
          {error}
        </p>
      )}
    </div>
  )
}
