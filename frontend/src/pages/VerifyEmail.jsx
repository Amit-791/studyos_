import { useEffect, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { api } from '../api'
import { useAuth } from '../auth'

export default function VerifyEmail() {
  const [params] = useSearchParams()
  const token = params.get('token') || ''
  const { refresh } = useAuth()
  const [state, setState] = useState(token ? 'working' : 'bad')
  const [message, setMessage] = useState(token ? '' : 'This link is incomplete.')

  // The link can be used only once, so make sure we send it exactly once.
  const sent = useRef(false)
  useEffect(() => {
    if (!token || sent.current) return
    sent.current = true
    api
      .verifyEmail(token)
      .then((res) => {
        setState('ok')
        setMessage(res.detail)
        refresh()
      })
      .catch((err) => {
        setState('bad')
        setMessage(err.message)
      })
  }, [token, refresh])

  return (
    <div className="auth-wrap">
      <div className="auth-card">
        <p className="eyebrow">StudyOS</p>
        <h1>Email verification</h1>
        {state === 'working' && <p className="muted">Checking your link…</p>}
        {state === 'ok' && <p className="note note-ok">{message}</p>}
        {state === 'bad' && (
          <p className="alert" role="alert">
            {message}
          </p>
        )}
        <p className="muted small top-gap">
          <Link to="/">Continue to StudyOS</Link>
        </p>
      </div>
    </div>
  )
}
