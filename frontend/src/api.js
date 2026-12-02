// Everything that talks to the backend lives in this file.

const BASE = (import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000').replace(/\/$/, '')
const TOKEN_KEY = 'studyos_token'

// Browser storage can be blocked (private windows), so every access is wrapped.
export function getToken() {
  try {
    return localStorage.getItem(TOKEN_KEY)
  } catch {
    return null
  }
}

export function setToken(token) {
  try {
    if (token) localStorage.setItem(TOKEN_KEY, token)
    else localStorage.removeItem(TOKEN_KEY)
  } catch {
    /* ignore */
  }
}

// Called when the server says our token is no longer valid, so the app can log out.
let onUnauthorized = () => {}
export function setUnauthorizedHandler(fn) {
  onUnauthorized = fn
}

export class ApiError extends Error {
  constructor(message, status) {
    super(message)
    this.status = status
  }
}

// FastAPI sends either a text message or a list of field errors. Turn both into one sentence.
function messageFromDetail(detail) {
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    const parts = detail
      .map((d) => String(d.msg || '').replace(/^Value error, /, ''))
      .filter(Boolean)
    if (parts.length) return parts.join(' ')
  }
  return 'Something went wrong. Please try again.'
}

async function request(path, { method = 'GET', body, auth = true } = {}) {
  const headers = {}
  const isForm = body instanceof FormData // the browser sets the Content-Type for file uploads itself
  if (body !== undefined && !isForm) headers['Content-Type'] = 'application/json'
  const token = getToken()
  if (auth && token) headers.Authorization = `Bearer ${token}`

  let res
  try {
    res = await fetch(BASE + path, {
      method,
      headers,
      body: body === undefined ? undefined : isForm ? body : JSON.stringify(body),
    })
  } catch {
    throw new ApiError('Cannot reach the server. Is the backend running?', 0)
  }

  if (res.status === 204) return null

  let data = null
  try {
    data = await res.json()
  } catch {
    /* not JSON */
  }

  if (!res.ok) {
    // A wrong password on the login form is also a 401, but that call sends auth: false,
    // so it does not log anyone out.
    if (res.status === 401 && auth && token) onUnauthorized()
    throw new ApiError(messageFromDetail(data?.detail), res.status)
  }
  if (data === null) throw new ApiError('Unexpected response from the server.', res.status)
  return data
}

export const api = {
  signup: (email, password) => request('/auth/signup', { method: 'POST', body: { email, password }, auth: false }),
  login: (email, password) => request('/auth/login', { method: 'POST', body: { email, password }, auth: false }),
  me: () => request('/auth/me'),
  forgotPassword: (email) => request('/auth/forgot', { method: 'POST', body: { email }, auth: false }),
  resetPassword: (token, password) => request('/auth/reset', { method: 'POST', body: { token, password }, auth: false }),
  verifyEmail: (token) => request('/auth/verify', { method: 'POST', body: { token }, auth: false }),
  resendVerification: () => request('/auth/verify/resend', { method: 'POST' }),

  getProfile: () => request('/profile'),
  updateProfile: (body) => request('/profile', { method: 'PATCH', body }),

  scanCurriculum: (file) => {
    const form = new FormData()
    form.append('file', file)
    return request('/curriculum/scan', { method: 'POST', body: form })
  },
  applyCurriculum: (body) => request('/curriculum/apply', { method: 'POST', body }),

  listSemesters: () => request('/semesters'),
  createSemester: (body) => request('/semesters', { method: 'POST', body }),
  updateSemester: (id, body) => request(`/semesters/${id}`, { method: 'PATCH', body }),
  deleteSemester: (id) => request(`/semesters/${id}`, { method: 'DELETE' }),

  listCourses: (semesterId) => request(`/courses${semesterId ? `?semester_id=${semesterId}` : ''}`),
  createCourse: (body) => request('/courses', { method: 'POST', body }),
  updateCourse: (id, body) => request(`/courses/${id}`, { method: 'PATCH', body }),
  deleteCourse: (id) => request(`/courses/${id}`, { method: 'DELETE' }),

  listStandings: (semesterId) => request(`/courses/standing${semesterId ? `?semester_id=${semesterId}` : ''}`),

  getPlan: ({ today, days } = {}) => request(`/plan?today=${today}${days ? `&days=${days}` : ''}`),
  getGraph: () => request('/graph'),
  addDependency: (task_id, depends_on_id) => request('/graph/deps', { method: 'POST', body: { task_id, depends_on_id } }),
  removeDependency: (id) => request(`/graph/deps/${id}`, { method: 'DELETE' }),
  whatIf: (body) => request('/graph/whatif', { method: 'POST', body }),

  listLogs: (today) => request(`/study-log?days=14&today=${today}`),
  addLog: (body, today) => request(`/study-log?today=${today}`, { method: 'POST', body }),
  deleteLog: (id) => request(`/study-log/${id}`, { method: 'DELETE' }),
  logSummary: (today) => request(`/study-log/summary?today=${today}`),

  shareTask: (task_id) => request('/shared', { method: 'POST', body: { task_id } }),
  previewShared: (code) => request(`/shared/${encodeURIComponent(code.trim())}`),
  addShared: (code, course_id) => request(`/shared/${encodeURIComponent(code.trim())}/add`, { method: 'POST', body: { course_id } }),
  myShares: () => request('/shared/mine'),
  stopSharing: (code) => request(`/shared/${encodeURIComponent(code)}`, { method: 'DELETE' }),

  gradingScale: () => request('/grading-scale', { auth: false }),
  getCgpa: (target) => request(`/cgpa${target == null ? '' : `?target_cgpa=${target}`}`),
  savePrevious: (body) => request('/cgpa/previous', { method: 'PUT', body }),
  clearPrevious: () => request('/cgpa/previous', { method: 'DELETE' }),

  listTasks: ({ showDone = false } = {}) => request(`/tasks?show_done=${showDone}`),
  createTask: (body) => request('/tasks', { method: 'POST', body }),
  createTasksBulk: (tasks) => request('/tasks/bulk', { method: 'POST', body: { tasks } }),
  updateTask: (id, body) => request(`/tasks/${id}`, { method: 'PATCH', body }),
  deleteTask: (id) => request(`/tasks/${id}`, { method: 'DELETE' }),
}

// Downloads a file that needs the login token (so a plain link cannot be used).
export async function downloadFile(path, filename) {
  const token = getToken()
  let res
  try {
    res = await fetch(BASE + path, { headers: token ? { Authorization: `Bearer ${token}` } : {} })
  } catch {
    throw new ApiError('Cannot reach the server. Is the backend running?', 0)
  }
  if (!res.ok) throw new ApiError('Could not create the file. Please try again.', res.status)
  const url = URL.createObjectURL(await res.blob())
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  URL.revokeObjectURL(url)
}
