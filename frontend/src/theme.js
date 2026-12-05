// Dark / light theme. The choice is saved in the browser; first visit uses the dark teal look.
import { useSyncExternalStore } from 'react'

const KEY = 'studyos_theme'
const listeners = new Set()

function current() {
  return document.documentElement.dataset.theme === 'light' ? 'light' : 'dark'
}

export function setTheme(theme) {
  document.documentElement.dataset.theme = theme
  try {
    localStorage.setItem(KEY, theme)
  } catch {
    /* private window: the choice just lasts until reload */
  }
  const meta = document.querySelector('meta[name="theme-color"]')
  if (meta) meta.setAttribute('content', theme === 'light' ? '#0f766e' : '#12303a')
  listeners.forEach((fn) => fn())
}

export function useTheme() {
  const theme = useSyncExternalStore(
    (fn) => {
      listeners.add(fn)
      return () => listeners.delete(fn)
    },
    current,
    () => 'dark',
  )
  return [theme, () => setTheme(theme === 'dark' ? 'light' : 'dark')]
}
