import { Calendar } from '../components/Illustrations'
import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, downloadFile } from '../api'
import { formatDate, hoursText, todayLocal } from '../constants'

export default function Plan() {
  const [plan, setPlan] = useState(null)
  const [hours, setHours] = useState('')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [showAll, setShowAll] = useState(false)

  const load = useCallback(async () => {
    try {
      const p = await api.getPlan({ today: todayLocal() })
      setPlan(p)
      setHours(String(p.daily_hours))
      setError('')
    } catch (err) {
      setError(err.message)
    }
  }, [])

  useEffect(() => {
    load()
  }, [load])

  async function saveHours(e) {
    e.preventDefault()
    setNotice('')
    try {
      await api.updateProfile({ daily_hours: Number(hours) })
      await load()
    } catch (err) {
      setError(err.message)
    }
  }

  async function download(withPlan) {
    setNotice('')
    try {
      await downloadFile(`/calendar/export.ics?today=${todayLocal()}${withPlan ? '&include_plan=true' : ''}`, 'studyos.ics')
      setNotice('Downloaded. Open the file to add it to Google Calendar, Apple Calendar or Outlook.')
    } catch (err) {
      setError(err.message)
    }
  }

  if (!plan) return error ? <p className="alert" role="alert">{error}</p> : <p className="center-note">Loading…</p>

  const busyDays = plan.days.filter((d) => d.blocks.length > 0)
  const shown = showAll ? busyDays : busyDays.slice(0, 7)

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Study plan</h1>
          <p className="muted">Your open tasks spread over the days before their deadlines, most urgent first.</p>
        </div>
        <div className="actions">
          <button className="btn btn-ghost" onClick={() => download(false)}>
            Deadlines (.ics)
          </button>
          <button className="btn btn-ghost" onClick={() => download(true)}>
            Deadlines + plan (.ics)
          </button>
        </div>
      </div>

      {error && (
        <p className="alert" role="alert">
          {error}
        </p>
      )}
      {notice && <p className="note note-ok">{notice}</p>}

      <form className="card inline-form" onSubmit={saveHours}>
        <label className="field grow">
          <span>Hours you can study per day</span>
          <input type="number" min="0.5" max="16" step="0.5" value={hours} onChange={(e) => setHours(e.target.value)} required />
        </label>
        <button className="btn btn-primary" disabled={Number(hours) === plan.daily_hours}>
          Save
        </button>
        <p className="muted small grow">
          {plan.task_count} open task{plan.task_count !== 1 ? 's' : ''} need about {hoursText(plan.total_hours_needed)} in total. Set the hours
          on a task to make this more accurate.
        </p>
      </form>

      {plan.task_count === 0 ? (
        <div className="card empty">
          <Calendar />
          <h2>Nothing to plan</h2>
          <p className="muted">Add tasks with deadlines and your plan appears here.</p>
          <Link className="btn btn-primary" to="/">
            Go to Tasks
          </Link>
        </div>
      ) : (
        <>
          {plan.warnings.map((w) => (
            <p key={w} className="note note-warn">
              {w}
            </p>
          ))}
          {plan.warnings.length === 0 && <p className="note note-ok">Everything fits before its deadline.</p>}

          {plan.late.length > 0 && (
            <section className="card stack">
              <h2>Will not fit in time</h2>
              {plan.late.map((l) => (
                <p key={l.task_id} className="late-row">
                  <strong>{l.title}</strong> <span className="muted small">({l.course_name}) due {formatDate(l.deadline)}</span>
                  <br />
                  <span className="note-bad small">
                    {hoursText(l.short_hours)} short
                    {l.overdue && ' · already overdue'}
                    {l.blocked_by_prerequisite && ' · waiting for a task it depends on'}
                  </span>
                </p>
              ))}
            </section>
          )}

          {plan.weeks.length > 0 && (
            <section className="card stack">
              <h2>Weekly load</h2>
              {plan.weeks.slice(0, 8).map((w) => (
                <div key={w.week_start} className="week-row">
                  <span className="small">Week of {formatDate(w.week_start)}</span>
                  <div className="bar" aria-hidden="true">
                    <div className={`bar-fill${w.crunch ? ' bar-hot' : ''}`} style={{ width: `${Math.min(100, w.load_percent)}%` }} />
                  </div>
                  <span className="small">
                    {hoursText(w.scheduled_hours)} / {hoursText(w.capacity_hours)}
                    {w.crunch && <span className="tag tag-danger"> Crunch</span>}
                  </span>
                </div>
              ))}
            </section>
          )}

          <section className="stack">
            <h2>Day by day</h2>
            {shown.map((d) => (
              <article className="card" key={d.date}>
                <div className="day-head">
                  <strong>{d.date === plan.today ? 'Today' : formatDate(d.date)}</strong>
                  <span className="muted small">{hoursText(d.total_hours)}</span>
                </div>
                <ul className="blocks">
                  {d.blocks.map((b, i) => (
                    <li key={`${b.task_id}-${i}`}>
                      <span>
                        {b.title} <span className="muted small">· {b.course_name}</span>
                      </span>
                      <strong>{hoursText(b.hours)}</strong>
                    </li>
                  ))}
                </ul>
              </article>
            ))}
            {busyDays.length > 7 && (
              <button className="btn btn-ghost" onClick={() => setShowAll(!showAll)}>
                {showAll ? 'Show fewer days' : `Show all ${busyDays.length} days`}
              </button>
            )}
          </section>
        </>
      )}
    </>
  )
}
