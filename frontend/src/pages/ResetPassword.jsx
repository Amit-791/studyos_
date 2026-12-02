import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { api } from '../api'

export default function ResetPassword() {
  const [params] = useSearchParams()
  const token = params.get('token') || ''
  const [password, setPassword] = useState('')
  const [done, setDone] = useState(false)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(e) {
    e.preventDefault()
    setError('')
    setBusy(true)
    try {
      await api.resetPassword(token, password)
      setDone(true)
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="auth-wrap">
      <div className="auth-card">
        <p className="eyebrow">StudyOS</p>
        <h1>Choose a new password</h1>
        {!token ? (
          <p className="alert">This link is incomplete. Please open the link from your email again.</p>
        ) : done ? (
          <p className="note note-ok">Password changed. You can now log in with it.</p>
        ) : (
          <form onSubmit={submit} noValidate>
            <label className="field">
              <span>New password</span>
              <input
                type="password"
                autoComplete="new-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
                autoFocus
              />
              <small className="muted">At least 8 characters, mixing letters with numbers or symbols.</small>
            </label>
            {error && (
              <p className="alert" role="alert">
                {error}
              </p>
            )}
            <button className="btn btn-primary btn-block" disabled={busy}>
              {busy ? 'Saving…' : 'Change password'}
            </button>
          </form>
        )}
        <p className="muted small top-gap">
          <Link to="/login">Go to log in</Link>
        </p>
      </div>
    </div>
  )
}
