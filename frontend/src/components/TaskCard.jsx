import { useState } from 'react'
import { api } from '../api'
import { formatDate, todayLocal, typeLabel } from '../constants'
import TaskForm from './TaskForm'

export default function TaskCard({ task, rank, maxPriority, courses, onToggleDone, onUpdate, onDelete }) {
  const [editing, setEditing] = useState(false)
  const [shareCode, setShareCode] = useState('')
  const [shareError, setShareError] = useState('')

  async function share() {
    setShareError('')
    try {
      setShareCode((await api.shareTask(task.id)).code)
    } catch (err) {
      setShareError(err.message)
    }
  }

  if (editing) {
    return (
      <TaskForm
        courses={courses}
        initial={task}
        submitLabel="Save changes"
        onSubmit={async (values) => {
          await onUpdate(task.id, values)
          setEditing(false)
        }}
        onCancel={() => setEditing(false)}
      />
    )
  }

  const overdue = !task.done && task.deadline < todayLocal()
  // The bar compares this task with the top one on the list, so it needs no fixed thresholds.
  const barWidth = maxPriority > 0 ? Math.max(4, Math.round((task.priority / maxPriority) * 100)) : 0

  return (
    <article className={`card task ${task.done ? 'is-done' : ''}`}>
      <div className="task-rank" aria-label={`Rank ${rank}`}>
        #{rank}
      </div>

      <div className="task-main">
        <div className="task-head">
          <h3>{task.title}</h3>
          <span className="tag">{typeLabel(task.task_type)}</span>
          {task.score_percent != null && <span className="tag tag-ok">Scored {task.score_percent}%</span>}
          {overdue && <span className="tag tag-danger">Overdue</span>}
        </div>

        <p className="muted small">
          {task.course_name} · {task.weightage}% of grade · due {formatDate(task.deadline)}
        </p>

        <div className="priority-line">
          <div className="bar" aria-hidden="true">
            <div className="bar-fill" style={{ width: `${barWidth}%` }} />
          </div>
          <strong className="score" title="Priority score">
            {task.priority}
          </strong>
        </div>
        <p className="why small">{task.why}</p>
        {shareCode && (
          <p className="note note-ok">
            Share code: <strong className="code">{shareCode}</strong>. Classmates use "Add from a code" on their Tasks page.
          </p>
        )}
        {shareError && <p className="note note-warn">{shareError}</p>}
      </div>

      <div className="task-actions">
        <button className="btn btn-small" onClick={() => onToggleDone(task)}>
          {task.done ? 'Undo' : 'Done'}
        </button>
        <button className="btn btn-small btn-ghost" onClick={share}>
          Share
        </button>
        <button className="btn btn-small btn-ghost" onClick={() => setEditing(true)}>
          Edit
        </button>
        <button className="btn btn-small btn-danger" onClick={() => onDelete(task)}>
          Delete
        </button>
      </div>
    </article>
  )
}
