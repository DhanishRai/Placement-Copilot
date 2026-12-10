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

function LoginRoute() {
  const [params] = useSearchParams()
  const mode = params.get('reset') === '1' ? 'reset' : 'login'
  return <AuthForm key={mode} mode={mode}/>
}

function AppRoutes() {
  const { pathname, search } = useLocation()
  useLayoutEffect(() => {
    if (!window.location.hash) window.scrollTo(0, 0)
    const name = pathname === '/login' ? 'Login' : pathname === '/signup' ? 'Sign Up' : ''
    document.title = name ? name + ' | Career Co-Pilot' : 'AI Placement & Career Co-Pilot'
  }, [pathname, search])
  return <Routes>
    <Route path="/" element={<LandingPage/>}/>
    <Route path="/foundation" element={<FoundationPage/>}/>
    <Route element={<AuthLayout/>}>
      <Route path="/login" element={<LoginRoute/>}/>
      <Route path="/signup" element={<AuthForm key="signup" mode="signup"/>}/>
    </Route>
    <Route path="*" element={<LandingPage/>}/>
  </Routes>
}

createRoot(document.getElementById('root')).render(<StrictMode><BrowserRouter><AppRoutes/></BrowserRouter></StrictMode>)
