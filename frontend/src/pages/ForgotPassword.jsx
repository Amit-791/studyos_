import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import RecoveryCode from '../components/RecoveryCode'

export default function ForgotPassword() {
  const [username, setUsername] = useState('')
  const [code, setCode] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [newCode, setNewCode] = useState(null)
  const [done, setDone] = useState(false)

  async function submit(e) {
    e.preventDefault()
    setError('')
    setBusy(true)
    try {
      const res = await api.recover(username, code, password)
      setNewCode(res.recovery_code)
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
        {newCode && !done && (
          <>
            <p className="note note-ok">Your password was changed.</p>
            <p className="muted">The old recovery code is used up. Here is your new one:</p>
            <RecoveryCode code={newCode} onContinue={() => setDone(true)} buttonLabel="Done" />
          </>
        )}
        {done && (
          <p className="note note-ok">
            All set. <Link to="/login">Log in with your new password</Link>.
          </p>
        )}
        {!newCode && (
          <>
            <p className="muted">
              Enter your username, the recovery code you saved when you created your account, and a new password.
            </p>
            <form onSubmit={submit} noValidate>
              <label className="field">
                <span>Username</span>
                <input
                  autoComplete="username"
                  autoCapitalize="none"
                  autoCorrect="off"
                  spellCheck={false}
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  required
                />
              </label>
              <label className="field">
                <span>Recovery code</span>
                <input
                  className="mono"
                  autoComplete="off"
                  autoCapitalize="characters"
                  spellCheck={false}
                  value={code}
                  onChange={(e) => setCode(e.target.value)}
                  placeholder="XXXX-XXXX-XXXX-XXXX"
                  required
                />
              </label>
              <label className="field">
                <span>New password</span>
                <div className="input-with-button">
                  <input
                    type={showPassword ? 'text' : 'password'}
                    autoComplete="new-password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    required
                  />
                  <button type="button" className="inline-btn" aria-pressed={showPassword} onClick={() => setShowPassword((s) => !s)}>
                    {showPassword ? 'Hide' : 'Show'}
                  </button>
                </div>
                <small className="muted">At least 8 characters, mixing letters with numbers or symbols.</small>
              </label>
              {error && (
                <p className="alert" role="alert">
                  {error}
                </p>
              )}
              <button className="btn btn-primary btn-block" disabled={busy || !username || !code || !password}>
                {busy ? 'Please wait…' : 'Change password'}
              </button>
            </form>
            <p className="muted small top-gap">
              Lost the recovery code too? Ask the person who runs StudyOS to reset your account.
            </p>
          </>
        )}
        <p className="muted small top-gap">
          <Link to="/login">Back to log in</Link>
        </p>
      </div>
    </div>
  )
}
