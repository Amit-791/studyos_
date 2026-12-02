import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'

export default function ForgotPassword() {
  const [email, setEmail] = useState('')
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(e) {
    e.preventDefault()
    setError('')
    setBusy(true)
    try {
      const res = await api.forgotPassword(email)
      setMessage(res.detail)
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
        <h1>Forgot password</h1>
        <p className="muted">Enter your email and we will send you a link to choose a new password.</p>
        {message ? (
          <p className="note note-ok">{message} The link works for one hour.</p>
        ) : (
          <form onSubmit={submit} noValidate>
            <label className="field">
              <span>Email</span>
              <input type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
            </label>
            {error && (
              <p className="alert" role="alert">
                {error}
              </p>
            )}
            <button className="btn btn-primary btn-block" disabled={busy}>
              {busy ? 'Sending…' : 'Send reset link'}
            </button>
          </form>
        )}
        <p className="muted small top-gap">
          <Link to="/login">Back to log in</Link>
        </p>
      </div>
    </div>
  )
}
