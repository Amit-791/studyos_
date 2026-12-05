import { useEffect, useState } from 'react'
import { Link, NavLink, Outlet } from 'react-router-dom'
import { useAuth } from '../auth'
import ThemeToggle from './ThemeToggle'
import { Cap } from './Illustrations'

export default function Layout() {
  const { user, logout } = useAuth()
  const [menuOpen, setMenuOpen] = useState(false)
  useEffect(() => {
    if (!menuOpen) return
    const onKey = (e) => e.key === 'Escape' && setMenuOpen(false)
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [menuOpen])
  const close = () => setMenuOpen(false)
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
            <Link className="small email" to="/account" title="Account and recovery code">
              {user.username}
            </Link>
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
        <NavLink to="/account" className="tab-account" onClick={close}>
          Account
        </NavLink>
        <button type="button" className="btn btn-small tab-logout" onClick={logout}>
          Log out ({user.username})
        </button>
      </nav>
      {!user.has_recovery && (
        <div className="verify-banner" role="status">
          You have no recovery code yet, so a forgotten password cannot be reset.{' '}
          <Link className="link-btn" to="/account">
            Make one now
          </Link>
        </div>
      )}
      <main className="page">
        <Outlet />
      </main>
    </>
  )
}
