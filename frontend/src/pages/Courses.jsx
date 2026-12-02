import { useCallback, useEffect, useState } from 'react'
import { api } from '../api'
import CurriculumImport from '../components/CurriculumImport'
import { fmt, standingLines } from '../constants'

const DIFFICULTY = ['Very easy', 'Easy', 'Medium', 'Hard', 'Very hard']
const semName = (s) => `Semester ${s.number}${s.label ? ` · ${s.label}` : ''}`

function ProfileCard({ profile, onSave }) {
  const [branch, setBranch] = useState(profile.branch ?? '')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const first = !profile.branch

  async function submit(e) {
    e.preventDefault()
    setError('')
    setBusy(true)
    try {
      await onSave({ branch })
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="card inline-form" onSubmit={submit}>
      <label className="field grow">
        <span>{first ? 'Welcome! First, which branch are you in?' : 'Your branch'} ({profile.institute})</span>
        <input value={branch} onChange={(e) => setBranch(e.target.value)} maxLength={100} placeholder="Electrical Engineering" required />
      </label>
      <button className="btn btn-primary" disabled={busy || branch.trim() === (profile.branch ?? '')}>
        {busy ? 'Saving…' : 'Save'}
      </button>
      {error && (
        <p className="alert" role="alert">
          {error}
        </p>
      )}
    </form>
  )
}

function SemesterBar({ semesters, selected, onSelect, onChanged, onError }) {
  const [adding, setAdding] = useState(false)
  const [number, setNumber] = useState('')
  const [label, setLabel] = useState('')
  const current = semesters.find((s) => s.id === selected)

  async function add(e) {
    e.preventDefault()
    try {
      const created = await api.createSemester({ number: Number(number), label, make_current: false })
      setAdding(false)
      setNumber('')
      setLabel('')
      await onChanged(created.id)
    } catch (err) {
      onError(err.message)
    }
  }
  async function makeCurrent() {
    try {
      await api.updateSemester(current.id, { is_current: true })
      await onChanged(current.id)
    } catch (err) {
      onError(err.message)
    }
  }
  async function remove() {
    if (!window.confirm(`Delete ${semName(current)} with all its courses and tasks?`)) return
    try {
      await api.deleteSemester(current.id)
      await onChanged(null)
    } catch (err) {
      onError(err.message)
    }
  }

  return (
    <div className="card">
      <div className="inline-form">
        <label className="field grow">
          <span>Semester</span>
          <select value={selected ?? ''} onChange={(e) => onSelect(Number(e.target.value))}>
            {semesters.map((s) => (
              <option key={s.id} value={s.id}>
                {semName(s)}
                {s.is_current ? ' (current)' : ''} — {s.course_count} {s.course_count === 1 ? 'course' : 'courses'}, {fmt(s.total_credits)} credits
              </option>
            ))}
          </select>
        </label>
        {current && !current.is_current && (
          <button type="button" className="btn btn-ghost" onClick={makeCurrent}>
            Make current
          </button>
        )}
        {current && !current.is_current && (
          <button type="button" className="btn btn-danger" onClick={remove}>
            Delete
          </button>
        )}
        <button type="button" className="btn btn-ghost" onClick={() => setAdding(!adding)}>
          {adding ? 'Cancel' : 'Add semester'}
        </button>
      </div>
      {adding && (
        <form className="inline-form top-gap" onSubmit={add}>
          <label className="field">
            <span>Number (1–12)</span>
            <input type="number" min="1" max="12" value={number} onChange={(e) => setNumber(e.target.value)} required />
          </label>
          <label className="field grow">
            <span>Label (optional)</span>
            <input value={label} onChange={(e) => setLabel(e.target.value)} maxLength={50} placeholder="Monsoon 2026" />
          </label>
          <button className="btn btn-primary">Create</button>
        </form>
      )}
    </div>
  )
}

function CourseForm({ initial, submitLabel, onSubmit, onCancel }) {
  const num = (v) => (v == null ? '' : String(v))
  const [name, setName] = useState(initial?.name ?? '')
  const [code, setCode] = useState(initial?.code ?? '')
  const [credits, setCredits] = useState(num(initial?.credits))
  const [difficulty, setDifficulty] = useState(initial?.difficulty ?? 3)
  const [hours, setHours] = useState(num(initial?.hours_per_week))
  const [strength, setStrength] = useState(num(initial?.class_strength))
  const [target, setTarget] = useState(num(initial?.target_percent))
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const optional = (v) => (v === '' ? null : Number(v))

  async function submit(e) {
    e.preventDefault()
    setError('')
    setBusy(true)
    try {
      await onSubmit({
        name,
        code: code.trim() === '' ? null : code,
        credits: Number(credits),
        difficulty: Number(difficulty),
        hours_per_week: optional(hours),
        class_strength: optional(strength),
        target_percent: optional(target),
      })
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="card form-grid" onSubmit={submit}>
      <label className="field">
        <span>Course name</span>
        <input value={name} onChange={(e) => setName(e.target.value)} maxLength={100} placeholder="Signals and Systems" required autoFocus />
      </label>
      <label className="field">
        <span>Course code (optional)</span>
        <input value={code} onChange={(e) => setCode(e.target.value)} maxLength={20} placeholder="EE301" />
      </label>
      <label className="field">
        <span>Credits</span>
        <input type="number" min="0.5" max="12" step="0.5" value={credits} onChange={(e) => setCredits(e.target.value)} required />
      </label>
      <label className="field">
        <span>How hard does it feel?</span>
        <select value={difficulty} onChange={(e) => setDifficulty(e.target.value)}>
          {DIFFICULTY.map((label, i) => (
            <option key={label} value={i + 1}>
              {i + 1} — {label}
            </option>
          ))}
        </select>
      </label>
      <label className="field">
        <span>Study hours per week (optional)</span>
        <input type="number" min="0" max="80" step="0.5" value={hours} onChange={(e) => setHours(e.target.value)} />
      </label>
      <label className="field">
        <span>Class strength (optional)</span>
        <input type="number" min="1" max="5000" value={strength} onChange={(e) => setStrength(e.target.value)} />
      </label>
      <label className="field span-2">
        <span>Target (% of the whole course, optional)</span>
        <input type="number" min="0" max="100" step="0.5" value={target} onChange={(e) => setTarget(e.target.value)} placeholder="For example 70" />
        <small className="muted">
          Grades are often relative, so use the percentage you think you need. It is used to show what you still need,
          and to rank tasks of courses you are at risk in higher.
        </small>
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

export default function Courses() {
  const [profile, setProfile] = useState(null)
  const [semesters, setSemesters] = useState([])
  const [selected, setSelected] = useState(null)
  const [courses, setCourses] = useState([])
  const [standings, setStandings] = useState({})
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [adding, setAdding] = useState(false)
  const [editingId, setEditingId] = useState(null)
  const [importing, setImporting] = useState(false)
  const [notice, setNotice] = useState('')

  // Loads everything for one semester. With no id it falls back to the current semester.
  const load = useCallback(async (semesterId) => {
    try {
      const [p, sems] = await Promise.all([api.getProfile(), api.listSemesters()])
      const chosen = sems.find((s) => s.id === semesterId) ?? sems.find((s) => s.is_current) ?? sems[0]
      const [list, st] = await Promise.all([api.listCourses(chosen?.id), api.listStandings(chosen?.id)])
      setProfile(p)
      setSemesters(sems)
      setSelected(chosen?.id ?? null)
      setCourses(list)
      setStandings(Object.fromEntries(st.map((s) => [s.course_id, s])))
      setError('')
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    load(null)
  }, [load])

  const create = async (values) => {
    await api.createCourse({ ...values, semester_id: selected })
    setAdding(false)
    await load(selected)
  }
  const update = async (id, values) => {
    await api.updateCourse(id, values)
    setEditingId(null)
    await load(selected)
  }
  async function remove(course) {
    if (!window.confirm(`Delete "${course.name}" and all of its tasks?`)) return
    try {
      await api.deleteCourse(course.id)
      await load(selected)
    } catch (err) {
      setError(err.message)
    }
  }
  async function imported(res) {
    setImporting(false)
    setNotice(
      `Added ${res.courses_added} courses` +
        (res.semesters_created ? ` and ${res.semesters_created} new semesters` : '') +
        (res.courses_skipped ? ` (${res.courses_skipped} skipped because you already had them)` : '') +
        '.',
    )
    await load(selected)
  }
  const saveProfile = async (values) => {
    setProfile(await api.updateProfile(values))
  }

  if (loading) return <p className="center-note">Loading…</p>
  if (!profile) return <p className="alert" role="alert">{error}</p>

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Courses</h1>
          <p className="muted">Pick a semester, then add its courses with credits and how hard they feel.</p>
        </div>
        {!adding && !importing && selected && (
          <div className="actions">
            <button className="btn btn-ghost" onClick={() => { setNotice(''); setImporting(true) }}>
              Upload curriculum
            </button>
            <button className="btn btn-primary" onClick={() => setAdding(true)}>
              Add course
            </button>
          </div>
        )}
      </div>

      {error && (
        <p className="alert" role="alert">
          {error}
        </p>
      )}

      {notice && <p className="note note-ok">{notice}</p>}
      {importing && <CurriculumImport onDone={imported} onClose={() => setImporting(false)} />}

      <ProfileCard key={profile.branch ?? 'none'} profile={profile} onSave={saveProfile} />
      <SemesterBar
        semesters={semesters}
        selected={selected}
        onSelect={(id) => load(id)}
        onChanged={(id) => load(id)}
        onError={setError}
      />

      {adding && <CourseForm submitLabel="Add course" onSubmit={create} onCancel={() => setAdding(false)} />}

      {courses.length === 0 && !adding ? (
        <div className="card empty">
          <h2>No courses in this semester yet</h2>
          <p className="muted">Add the courses you are taking.</p>
        </div>
      ) : (
        <div className="stack">
          {courses.map((course) =>
            editingId === course.id ? (
              <CourseForm
                key={course.id}
                initial={course}
                submitLabel="Save changes"
                onSubmit={(values) => update(course.id, values)}
                onCancel={() => setEditingId(null)}
              />
            ) : (
              <article key={course.id} className="card course">
                <div className="course-body">
                  <h3>
                    {course.name}
                    {course.code && <span className="muted small"> · {course.code}</span>}
                  </h3>
                  <p className="muted small">
                    {fmt(course.credits)} credits · difficulty {course.difficulty}/5
                    {course.hours_per_week != null && ` · ${fmt(course.hours_per_week)} h/week`}
                    {course.class_strength != null && ` · ${course.class_strength} students`}
                    {course.target_percent != null && ` · target ${fmt(course.target_percent)}%`}
                  </p>
                  {standings[course.id] &&
                    standingLines(standings[course.id]).map((line, i) => (
                      <p key={i} className={`note note-${line.tone}`}>
                        {line.text}
                      </p>
                    ))}
                </div>
                <div className="task-actions">
                  <button className="btn btn-small btn-ghost" onClick={() => setEditingId(course.id)}>
                    Edit
                  </button>
                  <button className="btn btn-small btn-danger" onClick={() => remove(course)}>
                    Delete
                  </button>
                </div>
              </article>
            ),
          )}
        </div>
      )}
    </>
  )
}
