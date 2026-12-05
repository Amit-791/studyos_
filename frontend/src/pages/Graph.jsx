import { Calendar } from '../components/Illustrations'
import { useCallback, useEffect, useState } from 'react'
import { api } from '../api'
import { formatDate, hoursText, todayLocal } from '../constants'

export default function Graph() {
  const [graph, setGraph] = useState(null)
  const [error, setError] = useState('')
  const [task, setTask] = useState('')
  const [prereq, setPrereq] = useState('')
  const [whatTask, setWhatTask] = useState('')
  const [delay, setDelay] = useState('3')
  const [result, setResult] = useState(null)

  const load = useCallback(async () => {
    try {
      setGraph(await api.getGraph())
      setError('')
    } catch (err) {
      setError(err.message)
    }
  }, [])
  useEffect(() => {
    load()
  }, [load])

  async function act(fn) {
    try {
      await fn()
      setError('')
      setResult(null)
      await load()
    } catch (err) {
      setError(err.message)
    }
  }

  async function simulate(e) {
    e.preventDefault()
    setError('')
    try {
      setResult(await api.whatIf({ task_id: Number(whatTask), delay_days: Number(delay), today: todayLocal() }))
    } catch (err) {
      setResult(null)
      setError(err.message)
    }
  }

  if (!graph) return error ? <p className="alert" role="alert">{error}</p> : <p className="center-note">Loading…</p>

  const open = graph.nodes.filter((n) => !n.done)
  const byId = Object.fromEntries(graph.nodes.map((n) => [n.id, n]))
  const levels = [...new Set(graph.nodes.map((n) => n.level))].sort((a, b) => a - b)
  const edgesOf = (id) => graph.edges.filter((e) => e.task_id === id)

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Dependencies</h1>
          <p className="muted">Say which task has to be finished before another can start. The study plan and the what-if tool respect this.</p>
        </div>
      </div>

      {error && (
        <p className="alert" role="alert">
          {error}
        </p>
      )}

      {graph.nodes.length < 2 ? (
        <div className="card empty">
          <Calendar />
          <h2>Add at least two tasks first</h2>
          <p className="muted">Dependencies link tasks of this semester.</p>
        </div>
      ) : (
        <>
          <form
            className="card inline-form"
            onSubmit={(e) => {
              e.preventDefault()
              act(() => api.addDependency(Number(task), Number(prereq)))
            }}
          >
            <label className="field grow">
              <span>This task…</span>
              <select value={task} onChange={(e) => setTask(e.target.value)} required>
                <option value="">Choose a task</option>
                {open.map((n) => (
                  <option key={n.id} value={n.id}>
                    {n.title} ({n.course_name})
                  </option>
                ))}
              </select>
            </label>
            <label className="field grow">
              <span>…can only start after this one is done</span>
              <select value={prereq} onChange={(e) => setPrereq(e.target.value)} required>
                <option value="">Choose a task</option>
                {open.map((n) => (
                  <option key={n.id} value={n.id}>
                    {n.title} ({n.course_name})
                  </option>
                ))}
              </select>
            </label>
            <button className="btn btn-primary" disabled={!task || !prereq}>
              Link
            </button>
          </form>

          <div className="levels">
            {levels.map((lv) => (
              <div key={lv} className="level">
                <h3 className="muted small">{lv === 0 ? 'Can start now' : `Step ${lv + 1}`}</h3>
                {graph.nodes
                  .filter((n) => n.level === lv)
                  .map((n) => (
                    <article key={n.id} className={`card node${n.done ? ' is-done' : ''}`}>
                      <strong>{n.title}</strong>
                      <span className="muted small">
                        {n.course_name} · due {formatDate(n.deadline)}
                      </span>
                      {n.blocked && <span className="tag tag-danger">Blocked</span>}
                      {edgesOf(n.id).map((e) => (
                        <span key={e.id} className="small">
                          after <em>{byId[e.depends_on_id]?.title}</em>{' '}
                          <button className="link-btn" onClick={() => act(() => api.removeDependency(e.id))} aria-label={`Remove dependency on ${byId[e.depends_on_id]?.title}`}>
                            remove
                          </button>
                        </span>
                      ))}
                    </article>
                  ))}
              </div>
            ))}
          </div>

          <section className="card stack">
            <h2>What if I put something off?</h2>
            <form className="inline-form" onSubmit={simulate}>
              <label className="field grow">
                <span>Task</span>
                <select value={whatTask} onChange={(e) => setWhatTask(e.target.value)} required>
                  <option value="">Choose a task</option>
                  {open.map((n) => (
                    <option key={n.id} value={n.id}>
                      {n.title} ({n.course_name})
                    </option>
                  ))}
                </select>
              </label>
              <label className="field">
                <span>Delay (days)</span>
                <input type="number" min="1" max="60" value={delay} onChange={(e) => setDelay(e.target.value)} required />
              </label>
              <button className="btn btn-primary" disabled={!whatTask}>
                Simulate
              </button>
            </form>

            {result && (
              <div className="stack">
                <p className={`note ${result.newly_late.length ? 'note-bad' : 'note-ok'}`}>{result.verdict}</p>
                <p className="muted small">
                  Hours that will not fit: {hoursText(result.baseline_hours_short)} now, {hoursText(result.scenario_hours_short)} after the delay.
                </p>
                {result.finish_later.length > 0 && (
                  <ul className="blocks">
                    {result.finish_later.slice(0, 8).map((m) => (
                      <li key={m.task_id}>
                        <span>{m.title}</span>
                        <span className="muted small">
                          {m.days_later} day{m.days_later !== 1 ? 's' : ''} later ({formatDate(m.finishes)})
                        </span>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            )}
          </section>
        </>
      )}
    </>
  )
}
