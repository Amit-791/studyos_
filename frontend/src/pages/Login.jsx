import { Books } from '../components/Illustrations'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useAuth } from '../auth'

export default function Login() {
  const { login, signup } = useAuth()
  const [mode, setMode] = useState('login') // 'login' or 'signup'
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const isSignup = mode === 'signup'

  async function submit(e) {
    e.preventDefault()
    setError('')
    setBusy(true)
    try {
      if (isSignup) await signup(email, password)
      else await login(email, password)
      // On success the router sends us to the dashboard.
    } catch (err) {
      setError(err.message)
      setBusy(false)
    }
  }

  function switchMode() {
    setMode(isSignup ? 'login' : 'signup')
    setError('')
  }

  return (
    <div className="auth-wrap">
      <div className="auth-card">
        <Books />
        <p className="eyebrow">StudyOS</p>
        <h1>{isSignup ? 'Create account' : 'Log in'}</h1>
        <p className="muted">
          {isSignup ? 'Your courses and tasks are saved to your account.' : 'Use your email and password.'}
        </p>

        <form onSubmit={submit} noValidate>
          <label className="field">
            <span>Email</span>
            <input
              type="email"
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="name@college.ac.in"
              required
            />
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

          <button className="btn btn-primary btn-block" disabled={busy || !email || !password}>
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
