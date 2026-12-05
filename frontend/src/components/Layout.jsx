import { useEffect, useState } from 'react'
import { NavLink, Outlet } from 'react-router-dom'
import { api } from '../api'
import { useAuth } from '../auth'
import ThemeToggle from './ThemeToggle'
import { Cap } from './Illustrations'

export default function Layout() {
  const { user, logout } = useAuth()
  const [verifyMsg, setVerifyMsg] = useState('')
  const [menuOpen, setMenuOpen] = useState(false)
  useEffect(() => {
    if (!menuOpen) return
    const onKey = (e) => e.key === 'Escape' && setMenuOpen(false)
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [menuOpen])
  const close = () => setMenuOpen(false)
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
          <div className="brand-block">
            <span className="brand">StudyOS</span>
            <span className="tagline">Intelligent academic planning for IIT Jodhpur</span>
          </div>
          <Cap />
          <div className="topbar-user">
            <span className="small email">{user.email}</span>
            <ThemeToggle />
            <button className="btn btn-ghost btn-small logout-desktop" onClick={logout}>
              Log out
            </button>
            <button
              type="button"
              className="btn btn-ghost btn-small menu-btn"
              aria-label={menuOpen ? 'Close menu' : 'Open menu'}
              aria-expanded={menuOpen}
              aria-controls="main-nav"
              onClick={() => setMenuOpen(!menuOpen)}
            >
              <span className="bars" aria-hidden="true">
                <i />
                <i />
                <i />
              </span>
            </button>
          </div>
        </div>
      </header>
      <nav id="main-nav" className={`tabs${menuOpen ? ' open' : ''}`} aria-label="Main">
        <NavLink to="/" end onClick={close}>
          Tasks
        </NavLink>
        <NavLink to="/plan" onClick={close}>
          Plan
        </NavLink>
        <NavLink to="/graph" onClick={close}>
          Depends
        </NavLink>
        <NavLink to="/log" onClick={close}>
          Log
        </NavLink>
        <NavLink to="/courses" onClick={close}>
          Courses
        </NavLink>
        <NavLink to="/cgpa" onClick={close}>
          CGPA
        </NavLink>
        <button type="button" className="btn btn-small tab-logout" onClick={logout}>
          Log out ({user.email})
        </button>
      </nav>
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
