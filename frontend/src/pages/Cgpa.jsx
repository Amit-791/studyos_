import { useCallback, useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import { fmt } from '../constants'

export default function Cgpa() {
  const [scale, setScale] = useState({})
  const [courses, setCourses] = useState([])
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  // earlier semesters
  const [prevCgpa, setPrevCgpa] = useState('')
  const [prevCredits, setPrevCredits] = useState('')
  const [prevError, setPrevError] = useState('')
  const filledPrev = useRef(false)

  // target CGPA
  const [targetInput, setTargetInput] = useState('')
  const [target, setTarget] = useState(null)

  const load = useCallback(async () => {
    try {
      const [sc, cs, res] = await Promise.all([api.gradingScale(), api.listCourses(), api.getCgpa(target)])
      setScale(sc)
      setCourses(cs)
      setResult(res)
      if (!filledPrev.current) {
        filledPrev.current = true
        if (res.prev_cgpa != null) setPrevCgpa(String(res.prev_cgpa))
        if (res.prev_credits != null) setPrevCredits(String(res.prev_credits))
      }
      setError('')
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }, [target])

  useEffect(() => {
    load()
  }, [load])

  async function changeGrade(course, grade) {
    try {
      await api.updateCourse(course.id, { expected_grade: grade || null })
      await load()
    } catch (err) {
      setError(err.message)
    }
  }

  async function savePrevious(e) {
    e.preventDefault()
    setPrevError('')
    try {
      await api.savePrevious({ cgpa: Number(prevCgpa), credits: Number(prevCredits) })
      await load()
    } catch (err) {
      setPrevError(err.message)
    }
  }

  async function clearPrevious() {
    setPrevError('')
    try {
      await api.clearPrevious()
      setPrevCgpa('')
      setPrevCredits('')
      await load()
    } catch (err) {
      setPrevError(err.message)
    }
  }

  function applyTarget(e) {
    e.preventDefault()
    setTarget(targetInput === '' ? null : Number(targetInput))
  }

  if (loading) return <p className="center-note">Loading…</p>

  const maxPoints = Math.max(0, ...Object.values(scale))
  const hasPrev = result?.prev_credits > 0

  let targetNote = null
  if (result?.target_status === 'secured') {
    targetNote = {
      tone: 'ok',
      text: `Your target of ${fmt(result.target_cgpa)} is already secured: it holds even with an SGPA of 0 this semester.`,
    }
  } else if (result?.target_status === 'reachable') {
    targetNote = {
      tone: 'warn',
      text: `To finish with a CGPA of ${fmt(result.target_cgpa)} you need an SGPA of ${fmt(result.required_sgpa)} this semester, across all ${fmt(result.total_credits)} credits.`,
    }
  } else if (result?.target_status === 'unreachable') {
    targetNote = {
      tone: 'bad',
      text: `A CGPA of ${fmt(result.target_cgpa)} is out of reach this semester: you would need an SGPA of ${fmt(result.required_sgpa)}, but the maximum is ${maxPoints}.`,
    }
  }

  return (
    <>
      <div className="page-head">
        <div>
          <h1>CGPA predictor</h1>
          <p className="muted">Pick the grade you expect in each course to see your SGPA and CGPA.</p>
        </div>
      </div>

      {error && (
        <p className="alert" role="alert">
          {error}
        </p>
      )}

      {courses.length === 0 ? (
        <div className="card empty">
          <h2>Add a course first</h2>
          <p className="muted">The predictor uses the courses you added and their credits.</p>
          <Link className="btn btn-primary" to="/courses">
            Go to Courses
          </Link>
        </div>
      ) : (
        <>
          <div className="stats">
            <div className="stat">
              <span className="muted small">SGPA (this semester)</span>
              <span className="value">{result.sgpa != null ? fmt(result.sgpa) : '–'}</span>
              <span className="muted small">
                {result.courses_missing_grade > 0
                  ? `${result.courses_missing_grade} course${result.courses_missing_grade > 1 ? 's' : ''} without a grade are left out`
                  : 'All courses included'}
              </span>
            </div>
            <div className="stat">
              <span className="muted small">CGPA after this semester</span>
              <span className="value">{result.cgpa != null ? fmt(result.cgpa) : '–'}</span>
              <span className="muted small">
                {hasPrev ? `Includes ${fmt(result.prev_credits)} earlier credits` : 'No earlier semesters entered'}
              </span>
            </div>
          </div>

          <section className="stack" aria-label="Expected grades">
            <h2>Expected grades</h2>
            {courses.map((course) => (
              <div key={course.id} className="card grade-row">
                <div>
                  <h3>{course.name}</h3>
                  <p className="muted small">{fmt(course.credits)} credits</p>
                </div>
                <select
                  aria-label={`Expected grade for ${course.name}`}
                  value={course.expected_grade ?? ''}
                  onChange={(e) => changeGrade(course, e.target.value)}
                >
                  <option value="">No grade yet</option>
                  {Object.entries(scale).map(([letter, points]) => (
                    <option key={letter} value={letter}>
                      {letter} ({points})
                    </option>
                  ))}
                </select>
              </div>
            ))}
          </section>

          <section className="card stack">
            <h2>Earlier semesters</h2>
            <p className="muted small">Enter your CGPA and total credits before this semester, so the CGPA above is correct.</p>
            <form className="inline-form" onSubmit={savePrevious}>
              <label className="field">
                <span>CGPA so far</span>
                <input type="number" min="0" max={maxPoints} step="0.01" value={prevCgpa} onChange={(e) => setPrevCgpa(e.target.value)} required />
              </label>
              <label className="field">
                <span>Credits completed</span>
                <input type="number" min="0" step="0.5" value={prevCredits} onChange={(e) => setPrevCredits(e.target.value)} required />
              </label>
              <button className="btn btn-primary">Save</button>
              {hasPrev && (
                <button type="button" className="btn btn-ghost" onClick={clearPrevious}>
                  Clear
                </button>
              )}
            </form>
            {prevError && (
              <p className="alert" role="alert">
                {prevError}
              </p>
            )}
          </section>

          <section className="card stack">
            <h2>What SGPA do I need?</h2>
            <p className="muted small">Enter the CGPA you want to finish the semester with.</p>
            <form className="inline-form" onSubmit={applyTarget}>
              <label className="field">
                <span>Target CGPA</span>
                <input type="number" min="0" max={maxPoints} step="0.01" value={targetInput} onChange={(e) => setTargetInput(e.target.value)} placeholder="For example 8.5" />
              </label>
              <button className="btn btn-primary">Check</button>
            </form>
            {targetNote && <p className={`note note-${targetNote.tone}`}>{targetNote.text}</p>}
          </section>

          <p className="muted small">
            Grades are your own estimate. Points used: {Object.entries(scale).map(([l, p]) => `${l} = ${p}`).join(', ')}.
          </p>
        </>
      )}
    </>
  )
}
