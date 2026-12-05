import { useState } from 'react'
import { api } from '../api'
import { useAuth } from '../auth'
import RecoveryCode from '../components/RecoveryCode'

export default function Account() {
  const { user, refresh } = useAuth()
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [code, setCode] = useState(null)
  const [asking, setAsking] = useState(false)

  async function makeCode(e) {
    e.preventDefault()
    setError('')
    setBusy(true)
    try {
      const res = await api.newRecoveryCode(password)
      setCode(res.recovery_code)
      setPassword('')
      setAsking(false)
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  async function done() {
    setCode(null)
    await refresh()
  }

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Account</h1>
          <p className="muted">
            Signed in as <strong>{user.username}</strong>.
          </p>
        </div>
      </div>

      <section className="card">
        <h2>Recovery code</h2>
        {code ? (
          <>
            <p className="note note-ok">Your new recovery code is ready. The old one no longer works.</p>
            <RecoveryCode code={code} onContinue={done} buttonLabel="Done" />
          </>
        ) : (
          <>
            <p className="muted">
              {user.has_recovery
                ? 'You have a recovery code. It is the only way to reset a forgotten password. If you lost it, make a new one (the old one stops working).'
                : 'You do not have a recovery code yet. Make one now, so you can reset your password if you forget it.'}
            </p>
            {asking ? (
              <form className="inline-form" onSubmit={makeCode}>
                <label className="field grow">
                  <span>Your password</span>
                  <input type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} required autoFocus />
                </label>
                <button className="btn btn-primary" disabled={busy || !password}>
                  {busy ? 'Please wait…' : 'Make code'}
                </button>
                <button type="button" className="btn btn-ghost" onClick={() => setAsking(false)}>
                  Cancel
                </button>
              </form>
            ) : (
              <button className="btn btn-primary" onClick={() => setAsking(true)}>
                {user.has_recovery ? 'Make a new recovery code' : 'Make my recovery code'}
              </button>
            )}
            {error && (
              <p className="alert top-gap" role="alert">
                {error}
              </p>
            )}
          </>
        )}
      </section>
    </>
  )
}
