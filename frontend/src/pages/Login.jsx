import { Books } from '../components/Illustrations'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import { useAuth } from '../auth'
import RecoveryCode from '../components/RecoveryCode'

export default function Login() {
  const { login } = useAuth()
  const [mode, setMode] = useState('login') // 'login' or 'signup'
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [newAccount, setNewAccount] = useState(null) // { code } shown once after signup

  const isSignup = mode === 'signup'

  async function submit(e) {
    e.preventDefault()
    setError('')
    setBusy(true)
    try {
      if (isSignup) {
        const res = await api.signup(username, password)
        setNewAccount({ code: res.recovery_code })
        setBusy(false)
      } else {
        await login(username, password)
        // On success the router sends us to the dashboard.
      }
    } catch (err) {
      setError(err.message)
      setBusy(false)
    }
  }

  // The account is created, but we only log in after the recovery code has been saved.
  async function finishSignup() {
    setBusy(true)
    try {
      await login(username, password)
    } catch (err) {
      setNewAccount(null)
      setMode('login')
      setError(err.message)
      setBusy(false)
    }
  }

  function switchMode() {
    setMode(isSignup ? 'login' : 'signup')
    setError('')
  }

  if (newAccount) {
    return (
      <div className="auth-wrap">
        <div className="auth-card">
          <Books />
          <p className="eyebrow">StudyOS</p>
          <h1>Account created</h1>
          <RecoveryCode code={newAccount.code} onContinue={finishSignup} buttonLabel={busy ? 'Please wait…' : 'Continue to StudyOS'} />
        </div>
      </div>
    )
  }

  return (
    <div className="auth-wrap">
      <div className="auth-card">
        <Books />
        <p className="eyebrow">StudyOS</p>
        <h1>{isSignup ? 'Create account' : 'Log in'}</h1>
        <p className="muted">
          {isSignup ? 'Choose a username and password. No email needed.' : 'Use your username and password.'}
        </p>

        <form onSubmit={submit} noValidate>
          <label className="field">
            <span>Username</span>
            <input
              type="text"
              autoComplete="username"
              autoCapitalize="none"
              autoCorrect="off"
              spellCheck={false}
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="for example b25ee1006"
              maxLength={60}
              required
            />
            {isSignup && <small className="muted">3 to 20 characters: letters, numbers, dot or underscore.</small>}
          </label>

          <label className="field">
            <span>Password</span>
            <div className="input-with-button">
              <input
                type={showPassword ? 'text' : 'password'}
                autoComplete={isSignup ? 'new-password' : 'current-password'}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
              />
              <button
                type="button"
                className="inline-btn"
                aria-pressed={showPassword}
                onClick={() => setShowPassword((s) => !s)}
              >
                {showPassword ? 'Hide' : 'Show'}
              </button>
            </div>
            {isSignup && <small className="muted">At least 8 characters, mixing letters with numbers or symbols.</small>}
            {!isSignup && (
              <small>
                <Link to="/forgot">Forgot password?</Link>
              </small>
            )}
          </label>

          {error && (
            <p className="alert" role="alert">
              {error}
            </p>
          )}

          <button className="btn btn-primary btn-block" disabled={busy || !username || !password}>
            {busy ? 'Please wait…' : isSignup ? 'Create account' : 'Log in'}
          </button>
        </form>

        <p className="switch muted">
          {isSignup ? 'Already have an account?' : 'New here?'}{' '}
          <button type="button" className="link-btn" onClick={switchMode}>
            {isSignup ? 'Log in' : 'Create an account'}
          </button>
        </p>
      </div>
    </div>
  )
}
