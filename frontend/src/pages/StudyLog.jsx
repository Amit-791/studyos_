import { Calendar } from '../components/Illustrations'
import { useCallback, useEffect, useState } from 'react'
import { api } from '../api'
import { formatDate, minutesText, todayLocal } from '../constants'

export default function StudyLog() {
  const [courses, setCourses] = useState([])
  const [tasks, setTasks] = useState([])
  const [logs, setLogs] = useState([])
  const [summary, setSummary] = useState(null)
  const [error, setError] = useState('')
  const [courseId, setCourseId] = useState('')
  const [taskId, setTaskId] = useState('')
  const [minutes, setMinutes] = useState('60')
  const [day, setDay] = useState(todayLocal())
  const [note, setNote] = useState('')

  const load = useCallback(async () => {
    try {
      const today = todayLocal()
      const [c, t, l, s] = await Promise.all([api.listCourses(), api.listTasks(), api.listLogs(today), api.logSummary(today)])
      setCourses(c)
      setTasks(t)
      setLogs(l)
      setSummary(s)
      setCourseId((cur) => cur || String(c[0]?.id ?? ''))
      setError('')
    } catch (err) {
      setError(err.message)
    }
  }, [])
  useEffect(() => {
    load()
  }, [load])

  async function add(e) {
    e.preventDefault()
    setError('')
    try {
      await api.addLog(
        { course_id: Number(courseId), task_id: taskId ? Number(taskId) : null, day, minutes: Number(minutes), note: note || null },
        todayLocal(),
      )
      setNote('')
      await load()
    } catch (err) {
      setError(err.message)
    }
  }
  async function remove(id) {
    try {
      await api.deleteLog(id)
      await load()
    } catch (err) {
      setError(err.message)
    }
  }

  if (!summary) return error ? <p className="alert" role="alert">{error}</p> : <p className="center-note">Loading…</p>

  const courseTasks = tasks.filter((t) => String(t.course_id) === courseId)

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Study log</h1>
          <p className="muted">
            Note down what you studied. {summary.streak_days > 0 ? `You are on a ${summary.streak_days}-day streak.` : 'Log today to start a streak.'}
          </p>
        </div>
      </div>

      {error && (
        <p className="alert" role="alert">
          {error}
        </p>
      )}

      {courses.length === 0 ? (
        <div className="card empty">
          <Calendar />
          <h2>Add a course first</h2>
        </div>
      ) : (
        <form className="card form-grid" onSubmit={add}>
          <label className="field">
            <span>Course</span>
            <select value={courseId} onChange={(e) => { setCourseId(e.target.value); setTaskId('') }}>
              {courses.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
          </label>
          <label className="field">
            <span>Task (optional)</span>
            <select value={taskId} onChange={(e) => setTaskId(e.target.value)}>
              <option value="">Just the course</option>
              {courseTasks.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.title}
                </option>
              ))}
            </select>
          </label>
          <label className="field">
            <span>Minutes</span>
            <input type="number" min="5" max="720" step="5" value={minutes} onChange={(e) => setMinutes(e.target.value)} required />
          </label>
          <label className="field">
            <span>Day</span>
            <input type="date" value={day} max={todayLocal()} onChange={(e) => setDay(e.target.value)} required />
          </label>
          <label className="field span-2">
            <span>Note (optional)</span>
            <input value={note} maxLength={200} onChange={(e) => setNote(e.target.value)} placeholder="What did you cover?" />
          </label>
          <div className="actions span-2">
            <button className="btn btn-primary">Add to log</button>
            {[30, 60, 90, 120].map((m) => (
              <button type="button" key={m} className="btn btn-ghost btn-small" onClick={() => setMinutes(String(m))}>
                {minutesText(m)}
              </button>
            ))}
          </div>
        </form>
      )}

      <section className="card stack">
        <h2>This week</h2>
        <p className="muted small">
          {minutesText(summary.total_minutes)} studied since Monday {formatDate(summary.week_start)}.
        </p>
        {summary.courses.map((c) => (
          <div key={c.course_id} className="week-row">
            <span className="small">{c.course_name}</span>
            <div className="bar" aria-hidden="true">
              <div className="bar-fill" style={{ width: `${Math.min(100, c.percent_of_target ?? (c.minutes ? 100 : 0))}%` }} />
            </div>
            <span className="small">
              {minutesText(c.minutes)}
              {c.target_minutes ? ` / ${minutesText(c.target_minutes)}` : ''}
            </span>
          </div>
        ))}
      </section>

      <section className="stack">
        <h2>Last 14 days</h2>
        {logs.length === 0 ? (
          <p className="muted">Nothing logged yet.</p>
        ) : (
          logs.map((l) => (
            <article className="card course" key={l.id}>
              <div className="course-body">
                <strong>
                  {minutesText(l.minutes)} · {l.course_name}
                </strong>
                <p className="muted small">
                  {formatDate(l.day)}
                  {l.note && ` · ${l.note}`}
                </p>
              </div>
              <button className="btn btn-small btn-danger" onClick={() => remove(l.id)}>
                Delete
              </button>
            </article>
          ))
        )}
      </section>
    </>
  )
}
