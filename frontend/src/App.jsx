import { Navigate, Route, Routes } from 'react-router-dom'
import { useAuth } from './auth'
import Layout from './components/Layout'
import Account from './pages/Account'
import Cgpa from './pages/Cgpa'
import Courses from './pages/Courses'
import Dashboard from './pages/Dashboard'
import Graph from './pages/Graph'
import ForgotPassword from './pages/ForgotPassword'
import Login from './pages/Login'
import Plan from './pages/Plan'
import StudyLog from './pages/StudyLog'

function RequireAuth({ children }) {
  const { user, loading } = useAuth()
  if (loading) return <p className="center-note">Loading…</p>
  if (!user) return <Navigate to="/login" replace />
  return children
}

function GuestOnly({ children }) {
  const { user, loading } = useAuth()
  if (loading) return <p className="center-note">Loading…</p>
  if (user) return <Navigate to="/" replace />
  return children
}

export default function App() {
  return (
    <Routes>
      <Route
        path="/login"
        element={
          <GuestOnly>
            <Login />
          </GuestOnly>
        }
      />
      <Route path="/forgot" element={<ForgotPassword />} />
      <Route
        element={
          <RequireAuth>
            <Layout />
          </RequireAuth>
        }
      >
        <Route index element={<Dashboard />} />
        <Route path="plan" element={<Plan />} />
        <Route path="graph" element={<Graph />} />
        <Route path="log" element={<StudyLog />} />
        <Route path="courses" element={<Courses />} />
        <Route path="cgpa" element={<Cgpa />} />
        <Route path="account" element={<Account />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}
