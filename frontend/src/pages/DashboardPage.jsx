import { Link, useOutletContext } from 'react-router-dom'
import DashboardOverview from '../components/dashboard/DashboardOverview'
import ResumeAnalysis from '../components/dashboard/ResumeAnalysis'
import CareerResults from '../components/dashboard/CareerResults'

export default function DashboardPage({ page }) {
  const context = useOutletContext()
  const { base, preview, analysisResult, setAnalysisResult, analysisHistory, setAnalysisHistory, getAnalysis, getLearningPlan, saveLearningProgress, getWeeklyAssessment, getAssessmentAttempt, submitWeeklyAssessment, updateLearningJourney } = context
  if (!page.path) return <DashboardOverview key={base} base={base} preview={preview} analysisResult={analysisResult} analysisHistory={analysisHistory} onSelectAnalysis={async record => { const [full, learning] = await Promise.all([getAnalysis(record.analysis_id), getLearningPlan(record.analysis_id)]); setAnalysisResult({ execution_mode: 'live', data_mode: full.market_data_mode, analysis_id: full.analysis_id, created_at: full.created_at, report: full.report, progress: full.progress || [], learning_plan: learning.plan, learning_progress: learning.progress || [], last_accessed_module: learning.last_accessed_module, assessment_summaries: learning.assessment_summaries || [] }) }} />
  if (page.path === 'resume') return <ResumeAnalysis base={base} result={analysisResult} onResult={setAnalysisResult} onHistory={setAnalysisHistory} />
  if (['results', 'market-insights', 'skill-gaps', 'learning-roadmap'].includes(page.path)) {
    return <CareerResults base={base} result={analysisResult} section={page.path} onClear={() => setAnalysisResult(null)}
      getWeeklyAssessment={getWeeklyAssessment}
      getAssessmentAttempt={getAssessmentAttempt}
      submitWeeklyAssessment={async (id, week, body) => {
        const result = await submitWeeklyAssessment(id, week, body)
        // The submission is already persisted at this point. A secondary summary
        // refresh must not make the saved attempt appear to have failed.
        try {
          const plan = await getLearningPlan(id)
          setAnalysisResult(current => current?.analysis_id === id ? { ...current, learning_progress: plan.progress, last_accessed_module: plan.last_accessed_module, assessment_summaries: plan.assessment_summaries } : current)
        } catch { /* Summary refresh can be retried on the next page load. */ }
        return result
      }}
      onSaveProgress={async (id, data) => { const saved = await saveLearningProgress(id, data); setAnalysisResult(current => current?.analysis_id === id ? { ...current, progress: saved.progress } : current); return saved }}
      onSaveLearningProgress={async (id, data) => { const saved = await updateLearningJourney(id, data); setAnalysisResult(current => current?.analysis_id === id ? { ...current, learning_progress: saved.progress, last_accessed_module: saved.last_accessed_module } : current); return saved }} />
  }
  return <>
    <header className="ds-page-head"><h1>{page.title}</h1>
      <p>{page.description}</p>
    </header>
    <section className="ds-placeholder"><page.icon aria-hidden="true" />
      <h2>Module placeholder</h2><p>The {page.title} module is awaiting implementation.</p>
      {analysisResult?.report && ['market-insights', 'skill-gaps', 'learning-roadmap'].includes(page.path) &&
        <Link to={base + '/results' + (page.path === 'learning-roadmap' ? '#roadmap' : '')}>View this session's analysis results</Link>}
      <Link to={base}>Back to overview</Link>
    </section>
  </>
}
