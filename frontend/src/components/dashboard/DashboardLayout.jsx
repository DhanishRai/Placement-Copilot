import { useEffect, useRef, useState } from 'react'
import { Outlet, useLocation } from 'react-router-dom'
import { useAuth } from '../../auth/AuthProvider'
import Sidebar from './Sidebar'
import TopNavigation from './TopNavigation'
import { workspacePages } from './workspacePages'
import '../../styles/dashboard.css'

export default function DashboardLayout({ preview = false }) {
  const base = preview ? '/dashboard/preview' : '/dashboard'
  const { pathname } = useLocation()
  const current = workspacePages.find(page => page.path === pathname.slice(base.length).replace(/^\/|\/$/g, '')) || workspacePages[0]
  const drawer = useRef(null)
  const { user, logout, getLatestAnalysis, getSavedAnalyses, getAnalysis, saveLearningProgress,
    getLearningPlan, getWeeklyAssessment, getAssessmentAttempt, submitWeeklyAssessment, updateLearningJourney } = useAuth()
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const [analysisResult, setAnalysisResult] = useState(null)
  const [analysisHistory, setAnalysisHistory] = useState([])
  useEffect(() => { if (!user) { setAnalysisResult(null); setAnalysisHistory([]) } }, [user])
  useEffect(() => {
    if (!user || preview) return
    const controller = new AbortController()
    Promise.all([getLatestAnalysis(controller.signal), getSavedAnalyses(controller.signal)]).then(async ([latest, history]) => {
      if (controller.signal.aborted) return
      const learning = latest.analysis ? await getLearningPlan(latest.analysis.analysis_id, controller.signal) : null
      if (controller.signal.aborted) return
      setAnalysisResult(latest.analysis ? { execution_mode: 'live', data_mode: latest.analysis.market_data_mode, analysis_id: latest.analysis.analysis_id, created_at: latest.analysis.created_at, report: latest.analysis.report, progress: latest.analysis.progress, learning_plan: learning?.plan, learning_progress: learning?.progress || [], last_accessed_module: learning?.last_accessed_module, assessment_summaries: learning?.assessment_summaries || [] } : null)
      setAnalysisHistory(history.analyses || [])
    }).catch(() => {
      if (!controller.signal.aborted) setError('Saved career data could not be loaded. Please retry by refreshing the dashboard.')
    })
    return () => controller.abort()
  }, [user, preview, getLatestAnalysis, getSavedAnalyses, getLearningPlan])
  useEffect(() => { drawer.current.close() }, [pathname])
  useEffect(() => {
    const desktop = window.matchMedia('(min-width: 48rem)')
    const close = () => { if (desktop.matches) drawer.current.close() }
    desktop.addEventListener('change', close)
    return () => desktop.removeEventListener('change', close)
  }, [])

  async function signOut() {
    drawer.current.close()
    setPending(true)
    setError('')
    try { await logout() }
    catch (failure) { setError(failure.message) }
    finally { setPending(false) }
  }
  const session = { preview, pending, signOut }
  return <div className="ds-layout px-system">
    <aside className="ds-desktop"><Sidebar base={base} session={session} /></aside>
    <dialog className="ds-drawer" aria-label="Workspace navigation" ref={drawer}
      onClick={e => { if (e.target === drawer.current) drawer.current.close() }}>
      <Sidebar base={base} session={session} onClose={() => drawer.current.close()} />
    </dialog>
    <div className="ds-column"><TopNavigation key={pathname} title={current.title} base={base} user={user}
      session={session} openSidebar={() => drawer.current.showModal()} />
      <main className="ds-content">
        {error && <p role="alert">{error}</p>}
        <div className="ds-page-transition" key={pathname}>
          <Outlet context={{ base, preview, analysisResult, setAnalysisResult, analysisHistory, setAnalysisHistory,
            getAnalysis, saveLearningProgress, getLearningPlan, getWeeklyAssessment, getAssessmentAttempt,
            submitWeeklyAssessment, updateLearningJourney }} />
        </div>
      </main>
    </div>
  </div>
}
