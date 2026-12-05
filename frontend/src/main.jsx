import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import App from './App'
import { AuthProvider } from './auth'
import './styles.css'
import './theme.css'
import ThemeToggle from './components/ThemeToggle'

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <BrowserRouter>
      <AuthProvider>
        <ThemeToggle floating />
        <App />
      </AuthProvider>
    </BrowserRouter>
  </StrictMode>,
)

// Offline-ready app shell, only in the real (built) site, not during development.
if ('serviceWorker' in navigator && import.meta.env.PROD) {
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('/sw.js').catch(() => {})
  })
}
