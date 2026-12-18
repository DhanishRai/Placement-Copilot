import { LayoutDashboard, FileText, ChartColumn, ListFilter, Route, Settings } from 'lucide-react'

export const workspacePages = [
  { path: '', title: 'Overview', icon: LayoutDashboard },
  { path: 'resume', title: 'My Resume', icon: FileText, description: 'Your resume and profile details.' },
  { path: 'results', title: 'Analysis Results', icon: ListFilter, description: 'Your latest temporary career report.' },
  { path: 'market-insights', title: 'Market Insights', icon: ChartColumn, description: 'Industry requirements for your target role.' },
  { path: 'skill-gaps', title: 'Skill Gaps', icon: ListFilter, description: 'Skills to develop for your chosen career.' },
  { path: 'learning-roadmap', title: 'Learning Roadmap', icon: Route, description: 'Your sequence of learning priorities.' },
  { path: 'settings', title: 'Settings', icon: Settings, description: 'Account and workspace preferences.' },
]
