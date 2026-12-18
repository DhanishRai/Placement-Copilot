import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { authService } from '../services/auth'
import { postMultipart, postAuthenticatedJson, getApiJson, putAuthenticatedJson } from '../services/api'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [session, setSession] = useState(null)
  const [authenticating, setAuthenticating] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    if (!session) return
    function expire() {
      if (Date.now() >= session.expiresAt) setSession(null)
    }
    const timer = setTimeout(expire, Math.max(0, session.expiresAt - Date.now()))
    window.addEventListener('focus', expire)
    return () => { clearTimeout(timer); window.removeEventListener('focus', expire) }
  }, [session])

  async function login(credentials, signal) {
    setError('')
    setAuthenticating(true)
    try {
      const started = Date.now()
      const grant = await authService.login(credentials, signal)
      const user = await authService.getCurrentUser(grant.access_token, signal)
      signal?.throwIfAborted()
      const expiresAt = started + grant.expires_in * 1000
      if (Date.now() >= expiresAt) throw new Error('Your login expired. Please sign in again.')
      setSession({ token: grant.access_token, user, expiresAt })
    } catch (failure) {
      if (!signal?.aborted) {
        setSession(null)
        setError(failure.message)
      }
      throw failure
    } finally { setAuthenticating(false) }
  }

  const getCurrentUser = useCallback(async (signal) => {
    if (!session) return null
    try {
      return await authService.getCurrentUser(session.token, signal)
    } catch (failure) {
      if (failure.status === 401) setSession(current => current === session ? null : current)
      throw failure
    }
  }, [session])

  const requestAnalysis = useCallback(async (mode, formData, signal) => {
    if (!session || Date.now() >= session.expiresAt) {
      setSession(null)
      throw new Error('Your session expired. Please sign in again.')
    }
    try {
      return mode === 'demo'
        ? await postAuthenticatedJson('analysis/demo', session.token, signal)
        : await postMultipart('analysis', formData, session.token, signal)
    } catch (failure) {
      if (failure.status === 401) setSession(null)
      throw failure
    }
  }, [session])

  const getSavedAnalyses = useCallback((signal) => session ? getApiJson('analysis/history', { token: session.token, signal }) : Promise.resolve({ analyses: [] }), [session])
  const getLatestAnalysis = useCallback((signal) => session ? getApiJson('analysis/latest', { token: session.token, signal }) : Promise.resolve({ analysis: null }), [session])
  const getAnalysis = useCallback((id, signal) => session ? getApiJson(`analysis/history/${id}`, { token: session.token, signal }) : Promise.reject(new Error('Please sign in again.')), [session])
  const saveLearningProgress = useCallback((analysisId, body, signal) => session ? putAuthenticatedJson(`analysis/${analysisId}/progress`, session.token, body, signal) : Promise.reject(new Error('Please sign in again.')), [session])
  const getLearningPlan = useCallback((id, signal) => session ? getApiJson(`analysis/history/${id}/learning-plan`, { token: session.token, signal }) : Promise.reject(new Error('Please sign in again.')), [session])
  const updateLearningJourney = useCallback((id, body, signal) => session ? putAuthenticatedJson(`analysis/history/${id}/learning-progress`, session.token, body, signal) : Promise.reject(new Error('Please sign in again.')), [session])
  const getWeeklyAssessment = useCallback((id, week, signal) => session ? getApiJson(`analysis/history/${id}/assessments/${week}`, { token: session.token, signal }) : Promise.reject(new Error('Please sign in again.')), [session])
  const getAssessmentAttempt = useCallback((id, week, attemptId, signal) => session ? getApiJson(`analysis/history/${id}/assessments/${week}/attempts/${attemptId}`, { token: session.token, signal }) : Promise.reject(new Error('Please sign in again.')), [session])
  const submitWeeklyAssessment = useCallback((id, week, body, signal) => session ? postAuthenticatedJson(`analysis/history/${id}/assessments/${week}`, session.token, signal, body, 45000) : Promise.reject(new Error('Please sign in again.')), [session])

  return <AuthContext.Provider value={{
    user: session?.user ?? null, authenticating, error, login, getCurrentUser,
    signup: authService.signup, requestAnalysis, getSavedAnalyses, getLatestAnalysis, getAnalysis, saveLearningProgress,
    getLearningPlan, updateLearningJourney, getWeeklyAssessment, getAssessmentAttempt, submitWeeklyAssessment,
    logout: () => { setSession(null); setError('') },
  }}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const auth = useContext(AuthContext)
  if (!auth) throw new Error('useAuth requires an AuthProvider.')
  return auth
}
