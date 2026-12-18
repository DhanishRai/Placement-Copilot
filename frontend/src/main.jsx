import { StrictMode, useLayoutEffect } from 'react'
import { BrowserRouter, Route, Routes, useLocation, useSearchParams } from 'react-router-dom'
import { createRoot } from 'react-dom/client'
import '@fontsource/anton/latin-400.css'
import '@fontsource-variable/dm-sans'
import './styles/foundation.css'
import FoundationPage from './pages/FoundationPage'
import LandingPage from './pages/LandingPage'
import AuthLayout from './pages/AuthLayout'
import AuthForm from './components/auth/AuthForm'

import { AuthProvider } from './auth/AuthProvider'
import { AuthBoundary } from './auth/AuthBoundary'
import DashboardPage from './pages/DashboardPage'
import DashboardLayout from './components/dashboard/DashboardLayout'
import { workspacePages } from './components/dashboard/workspacePages'

const dashboardRoutes = workspacePages.map(page => page.path
  ? <Route key={page.path} path={page.path} element={<DashboardPage page={page} />} />
  : <Route key="overview" index element={<DashboardPage page={page} />} />)

function LoginRoute() {
  const [params] = useSearchParams()
  const mode = params.get('reset') === '1' ? 'reset' : 'login'
  return <AuthForm key={mode} mode={mode}/>
}

function AppRoutes() {
  const { pathname, search } = useLocation()
  useLayoutEffect(() => {
    if (!window.location.hash) window.scrollTo(0, 0)
    const name = pathname === '/login' ? 'Login' : pathname === '/signup' ? 'Sign Up' : pathname.startsWith('/dashboard') ? 'Dashboard' : ''
    document.title = name ? name + ' | Career Co-Pilot' : 'AI Placement & Career Co-Pilot'
  }, [pathname, search])
  const routeKey = pathname.startsWith('/dashboard') ? '/dashboard' : pathname
  return <div className="ds-page-transition" key={routeKey}><Routes>
    <Route path="/" element={<LandingPage/>}/>
    <Route path="/foundation" element={<FoundationPage/>}/>
    <Route element={<AuthBoundary guestOnly/>}>
      <Route element={<AuthLayout/>}>
        <Route path="/login" element={<LoginRoute/>}/>
        <Route path="/signup" element={<AuthForm key="signup" mode="signup"/>}/>
      </Route>
    </Route>
    <Route element={<AuthBoundary/>}>
      <Route path="/dashboard" element={<DashboardLayout/>}>{dashboardRoutes}</Route>
    </Route>
    {import.meta.env.DEV && <Route path="/dashboard/preview" element={<DashboardLayout preview/>}>{dashboardRoutes}</Route>}
    <Route path="*" element={<LandingPage/>}/>
  </Routes></div>
}

createRoot(document.getElementById('root')).render(<StrictMode><BrowserRouter><AuthProvider><AppRoutes/></AuthProvider></BrowserRouter></StrictMode>)
