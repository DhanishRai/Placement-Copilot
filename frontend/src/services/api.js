const configuredBase = (import.meta.env.VITE_API_BASE_URL || (import.meta.env.DEV ? 'http://127.0.0.1:8001' : '/api')).replace(/\/+$/, '')
const apiBase = configuredBase.endsWith('/api') ? configuredBase : configuredBase + '/api'

export class ApiError extends Error {
  constructor(status) {
    const messages = {
      401: 'Your credentials could not be verified.',
      409: 'Registration could not be completed with this email. Try logging in.',
      422: 'Check your details and try again.',
      429: 'Too many login attempts. Try again in a minute.',
    }
    super(messages[status] || 'The service is unavailable. Please try again later.')
    this.status = status
  }
}

export async function requestJson(path, { method = 'GET', body, token, signal, expectedStatus } = {}) {
  const timeout = AbortSignal.timeout(15000)
  const headers = { Accept: 'application/json' }
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  if (token) headers.Authorization = 'Bearer ' + token
  try {
    const response = await fetch(apiBase + '/' + path.replace(/^\/+/, ''), {
      method, headers, body: JSON.stringify(body), credentials: 'omit', redirect: 'error',
      signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
    })
    if (!response.ok || (expectedStatus && response.status !== expectedStatus)) throw new ApiError(response.status)
    return await response.json()
  } catch (error) {
    if (signal?.aborted || error instanceof ApiError) throw error
    if (timeout.aborted) throw new Error('The request timed out. Please try again.')
    throw new Error('Could not reach the career service or read its response. Please try again.')
  }
}

export const getApiJson = (path, options) => requestJson(path, options)
export const getHealth = options => getApiJson('health', options)
