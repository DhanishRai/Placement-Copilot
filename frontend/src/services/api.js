const configuredBase = (import.meta.env.VITE_API_BASE_URL || (import.meta.env.DEV ? 'http://127.0.0.1:8001' : '/api')).replace(/\/+$/, '')
const apiBase = configuredBase.endsWith('/api') ? configuredBase : configuredBase + '/api'

export class ApiError extends Error {
  constructor(status, safeMessage) {
    const messages = {
      401: 'Your credentials could not be verified.',
      409: 'Registration could not be completed with this email. Try logging in.',
      422: 'Check your details and try again.',
      429: 'Too many login attempts. Try again in a minute.',
      404: 'Sample analysis is disabled on this server.',
      413: 'The resume exceeds the 10 MB upload limit.',
      503: 'Analysis is unavailable right now. Your resume was not analyzed.',
      504: 'Analysis timed out. Please try again later.',
    }
    super(safeMessage || messages[status] || 'The service is unavailable. Please try again later.')
    this.status = status
  }
}

export async function requestJson(path, { method = 'GET', body, token, signal, expectedStatus, timeoutMs = 15000 } = {}) {
  const timeout = AbortSignal.timeout(timeoutMs)
  const headers = { Accept: 'application/json' }
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  if (token) headers.Authorization = 'Bearer ' + token
  try {
    const response = await fetch(apiBase + '/' + path.replace(/^\/+/, ''), {
      method, headers, body: JSON.stringify(body), credentials: 'omit', redirect: 'error',
      signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
    })
    if (!response.ok || (expectedStatus && response.status !== expectedStatus)) {
      const assessmentMessages = {
        assessment_save_failed: 'The assessment result could not be saved. Please try again.',
        assessment_unavailable: 'This assessment is temporarily unavailable. Please try again shortly.',
      }
      let safeMessage
      if (path.includes('/assessments/')) {
        const problem = await response.json().catch(() => null)
        const code = problem?.detail?.code
        safeMessage = assessmentMessages[code] || (response.status === 422
          ? 'The submitted answers could not be validated. Check that every question has one answer.'
          : undefined)
      }
      throw new ApiError(response.status, safeMessage)
    }
    return await response.json()
  } catch (error) {
    if (signal?.aborted || error instanceof ApiError) throw error
    if (timeout.aborted) throw new Error('The request timed out. Please try again.')
    throw new Error('Could not reach the career service or read its response. Please try again.')
  }
}

export const getApiJson = (path, options) => requestJson(path, options)
export const getHealth = options => getApiJson('health', options)

export async function postMultipart(path, formData, token, signal) {
  const timeout = AbortSignal.timeout(360000)
  try {
    const response = await fetch(apiBase + '/' + path.replace(/^\/+/, ''), {
      method: 'POST', headers: { Accept: 'application/json', Authorization: 'Bearer ' + token },
      body: formData, credentials: 'omit', redirect: 'error',
      signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
    })
    if (!response.ok) {
      let safeMessage
      const problem = await response.json().catch(() => null)
      if (response.status === 503 && problem?.detail === 'Live market analysis is disabled by the operator.') {
        safeMessage = 'Live analysis is disabled on this server. Ask the operator to enable it before uploading a real resume.'
      } else if (response.status === 422) {
        const code = problem?.detail?.code
        if (code === 'resume_extraction_failed') {
          safeMessage = 'Could not extract readable text from this file. Make sure it is a text-based PDF or DOCX (not a scanned image).'
        } else if (code === 'invalid_student_profile') {
          safeMessage = 'Could not build a valid profile from this resume. Please try another PDF or DOCX.'
        } else if (code === 'insufficient_market_data') {
          safeMessage = 'Not enough job-market postings were found for this role.'
        } else if (typeof problem?.detail === 'string') {
          safeMessage = problem.detail
        }
      }
      throw new ApiError(response.status, safeMessage)
    }
    return await response.json()
  } catch (error) {
    if (signal?.aborted || error instanceof ApiError) throw error
    if (timeout.aborted) throw new Error('Analysis timed out. Please try again later.')
    throw new Error('Could not reach the career service. Please try again.')
  }
}

export async function postAuthenticatedJson(path, token, signal, body, timeoutMs) {
  return requestJson(path, { method: 'POST', token, signal, body, timeoutMs })
}

export async function putAuthenticatedJson(path, token, body, signal) {
  return requestJson(path, { method: 'PUT', token, body, signal })
}

export async function getAuthenticatedJson(path, token, signal) {
  return getApiJson(path, { token, signal })
}
