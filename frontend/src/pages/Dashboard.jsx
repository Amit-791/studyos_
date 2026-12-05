import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import TaskCard from '../components/TaskCard'
import AddFromCode from '../components/AddFromCode'
import BulkTaskForm from '../components/BulkTaskForm'
import TaskForm from '../components/TaskForm'
import { Checklist } from '../components/Illustrations'

export default function Dashboard() {
  const [tasks, setTasks] = useState([])
  const [courses, setCourses] = useState([])
  const [showDone, setShowDone] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [adding, setAdding] = useState(false)
  const [bulk, setBulk] = useState(false)
  const [fromCode, setFromCode] = useState(false)

  const load = useCallback(async () => {
    try {
      const [t, c] = await Promise.all([api.listTasks({ showDone }), api.listCourses()])
      setTasks(t)
      setCourses(c)
      setError('')
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }, [showDone])

  useEffect(() => {
    load()
  }, [load])

  // Runs an action, shows any error in the banner, and refreshes the list.
  async function act(fn) {
    try {
      await fn()
      setError('')
      await load()
    } catch (err) {
      setError(err.message)
    }
  }

  const createTask = async (values) => {
    await api.createTask(values)
    setAdding(false)
    await load()
  }
  const createBulk = async (list) => {
    await api.createTasksBulk(list)
    setBulk(false)
    await load()
  }
  const updateTask = async (id, values) => {
    await api.updateTask(id, values)
    await load()
  }
  const toggleDone = (task) => act(() => api.updateTask(task.id, { done: !task.done }))
  const deleteTask = (task) => {
    if (!window.confirm(`Delete "${task.title}"?`)) return
    return act(() => api.deleteTask(task.id))
  }

  const maxPriority = Math.max(0, ...tasks.map((t) => t.priority))

  if (loading) return <p className="center-note">Loading…</p>

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Your tasks</h1>
          <p className="muted">Highest priority first, for your current semester. Priority = weightage × course credits ÷ days left.</p>
        </div>
        {courses.length > 0 && !adding && !bulk && !fromCode && (
          <div className="actions">
            <button className="btn btn-ghost" onClick={() => setFromCode(true)}>
              Add from a code
            </button>
            <button className="btn btn-ghost" onClick={() => setBulk(true)}>
              Add several tasks
            </button>
            <button className="btn btn-primary" onClick={() => setAdding(true)}>
              Add task
            </button>
          </div>
        )}
      </div>

      {error && (
        <p className="alert" role="alert">
          {error}
        </p>
      )}

      {courses.length === 0 ? (
        <div className="card empty">
          <Checklist />
          <h2>Add a course first</h2>
          <p className="muted">Every task belongs to a course, and the course credits are used for the priority.</p>
          <Link className="btn btn-primary" to="/courses">
            Go to Courses
          </Link>
        </div>
      ) : (
        <>
          {adding && (
            <TaskForm courses={courses} submitLabel="Add task" onSubmit={createTask} onCancel={() => setAdding(false)} />
          )}

          {fromCode && (
            <AddFromCode
              courses={courses}
              onDone={async () => {
                setFromCode(false)
                await load()
              }}
              onCancel={() => setFromCode(false)}
            />
          )}
          {bulk && <BulkTaskForm courses={courses} onSubmit={createBulk} onCancel={() => setBulk(false)} />}

          <label className="check">
            <input type="checkbox" checked={showDone} onChange={(e) => setShowDone(e.target.checked)} />
            <span>Show finished tasks</span>
          </label>

          {tasks.length === 0 ? (
            <div className="card empty">
              <Checklist />
              <h2>No tasks yet</h2>
              <p className="muted">Add your first task to see it ranked here.</p>
            </div>
          ) : (
            <div className="stack">
              {tasks.map((task, i) => (
                <TaskCard
                  key={task.id}
                  task={task}
                  rank={i + 1}
                  maxPriority={maxPriority}
                  courses={courses}
                  onToggleDone={toggleDone}
                  onUpdate={updateTask}
                  onDelete={deleteTask}
                />
              ))}
            </div>
          )}
        </>
      )}
    </>
  )
}
