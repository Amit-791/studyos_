import { useRef, useState } from 'react'
import { api } from '../api'
import { fmt } from '../constants'

const CATEGORY = {
  IE: 'Institute engineering', IS: 'Institute science', IH: 'HSS', NH: 'Audit (humanities)', NE: 'Audit (engineering)',
  PC: 'Programme core', PE: 'Programme elective', OE: 'Open elective', PP: 'Project',
}

// Turns what the scanner read into editable rows. Non-graded audit courses start unticked,
// because they have no grade and would not count in your SGPA.
function toRows(scan) {
  return scan.semesters.map((sem) => ({
    number: sem.number,
    printedTotal: sem.printed_total,
    courses: sem.courses.map((c, i) => {
      const graded = c.credits > 0
      return {
        key: `${sem.number}-${i}`,
        include: graded,
        name: c.name,
        credits: String(graded ? c.credits : c.non_graded_credits),
        graded,
        category: c.category,
        placeholder: c.is_placeholder,
      }
    }),
  }))
}

export default function CurriculumImport({ onDone, onClose }) {
  const input = useRef(null)
  const [scan, setScan] = useState(null)
  const [rows, setRows] = useState([])
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function pick(e) {
    const file = e.target.files?.[0]
    if (!file) return
    setError('')
    setBusy(true)
    try {
      const result = await api.scanCurriculum(file)
      setScan(result)
      setRows(toRows(result))
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
      if (input.current) input.current.value = ''
    }
  }

  const edit = (semNumber, key, patch) =>
    setRows((rs) =>
      rs.map((s) => (s.number === semNumber ? { ...s, courses: s.courses.map((c) => (c.key === key ? { ...c, ...patch } : c)) } : s)),
    )
  const toggleSemester = (semNumber, include) =>
    setRows((rs) => rs.map((s) => (s.number === semNumber ? { ...s, courses: s.courses.map((c) => ({ ...c, include: include && c.graded })) } : s)))

  const chosen = rows.flatMap((s) => s.courses.filter((c) => c.include))

  async function save() {
    setError('')
    const semesters = rows
      .map((s) => ({
        number: s.number,
        courses: s.courses.filter((c) => c.include).map((c) => ({ name: c.name, credits: Number(c.credits) })),
      }))
      .filter((s) => s.courses.length > 0)
    setBusy(true)
    try {
      const res = await api.applyCurriculum({ semesters, branch: scan.branch_hint || undefined })
      await onDone(res)
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  if (!scan) {
    return (
      <div className="card stack">
        <div>
          <h2>Upload your curriculum</h2>
          <p className="muted">
            Upload the typed curriculum PDF of your branch (one where you can select the text, not a scan or photo). I will read
            the semester-wise plan and show you what I found. Nothing is saved until you confirm.
          </p>
        </div>
        <input ref={input} type="file" accept="application/pdf,.pdf" onChange={pick} disabled={busy} aria-label="Curriculum PDF" />
        {busy && <p className="muted">Reading the PDF…</p>}
        {error && (
          <p className="alert" role="alert">
            {error}
          </p>
        )}
        <div className="actions">
          <button type="button" className="btn btn-ghost" onClick={onClose}>
            Cancel
          </button>
        </div>
      </div>
    )
  }

  return (
    <div className="card stack">
      <div>
        <h2>Check what I found</h2>
        <p className="muted">
          Tick the courses to add, and fix any name or credits. Electives are placeholders: rename them once you choose the
          course. Unticked "audit" courses have no grade, so they stay out of your SGPA.
        </p>
      </div>

      {scan.warnings.map((w) => (
        <p key={w} className="note note-warn">
          {w}
        </p>
      ))}

      {rows.map((sem) => (
        <section key={sem.number} className="import-sem">
          <div className="import-sem-head">
            <h3>Semester {sem.number}</h3>
            <span className="muted small">
              {fmt(sem.courses.filter((c) => c.include).reduce((t, c) => t + (Number(c.credits) || 0), 0))} credits selected
              {sem.printedTotal != null && ` · PDF total ${fmt(sem.printedTotal)}`}
            </span>
            <button type="button" className="link-btn" onClick={() => toggleSemester(sem.number, !sem.courses.some((c) => c.include))}>
              {sem.courses.some((c) => c.include) ? 'Untick all' : 'Tick graded'}
            </button>
          </div>
          {sem.courses.map((c) => (
            <div className={`import-row${c.include ? '' : ' off'}`} key={c.key}>
              <input type="checkbox" checked={c.include} onChange={(e) => edit(sem.number, c.key, { include: e.target.checked })} aria-label={`Add ${c.name}`} />
              <div className="import-name">
                <input value={c.name} maxLength={100} onChange={(e) => edit(sem.number, c.key, { name: e.target.value })} aria-label="Course name" />
                <span className="muted small">
                  {CATEGORY[c.category] ?? c.category}
                  {!c.graded && ' · not graded'}
                  {c.placeholder && ' · choose later'}
                </span>
              </div>
              <input
                className="import-credits"
                type="number"
                min="0.5"
                max="12"
                step="0.5"
                value={c.credits}
                onChange={(e) => edit(sem.number, c.key, { credits: e.target.value })}
                aria-label="Credits"
              />
            </div>
          ))}
        </section>
      ))}

      {error && (
        <p className="alert" role="alert">
          {error}
        </p>
      )}
      <div className="actions">
        <button type="button" className="btn btn-primary" onClick={save} disabled={busy || chosen.length === 0}>
          {busy ? 'Saving…' : `Add ${chosen.length} courses`}
        </button>
        <button type="button" className="btn btn-ghost" onClick={() => setScan(null)}>
          Upload a different file
        </button>
        <button type="button" className="btn btn-ghost" onClick={onClose}>
          Cancel
        </button>
      </div>
    </div>
  )
}
