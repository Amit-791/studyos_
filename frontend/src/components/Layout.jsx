import { useState } from 'react'
import { NavLink, Outlet } from 'react-router-dom'
import { api } from '../api'
import { useAuth } from '../auth'

export default function Layout() {
  const { user, logout } = useAuth()
  const [verifyMsg, setVerifyMsg] = useState('')
  async function resend() {
    try {
      setVerifyMsg((await api.resendVerification()).detail)
    } catch (err) {
      setVerifyMsg(err.message)
    }
  }
  return (
    <>
      <header className="topbar">
        <div className="topbar-inner">
          <span className="brand">StudyOS</span>
          <nav className="nav" aria-label="Main">
            <NavLink to="/" end>
              Tasks
            </NavLink>
            <NavLink to="/plan">Plan</NavLink>
            <NavLink to="/graph">Depends</NavLink>
            <NavLink to="/log">Log</NavLink>
            <NavLink to="/courses">Courses</NavLink>
            <NavLink to="/cgpa">CGPA</NavLink>
          </nav>
          <div className="topbar-user">
            <span className="muted small email">{user.email}</span>
            <button className="btn btn-ghost" onClick={logout}>
              Log out
            </button>
          </div>
        </div>
      </header>
      {!user.email_verified && (
        <div className="verify-banner" role="status">
          Please verify your email: open the link we sent to <strong>{user.email}</strong>.{' '}
          {verifyMsg ? (
            <span>{verifyMsg}</span>
          ) : (
            <button className="link-btn" onClick={resend}>
              Send it again
            </button>
          )}
        </div>
      )}
      <main className="page">
        <Outlet />
      </main>
    </>
  )
}
