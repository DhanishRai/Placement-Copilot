import { useState } from 'react'
import { Link } from 'react-router-dom'
import { AuthInput, PasswordInput } from './AuthFields'
import { useAuth } from '../../auth/AuthProvider'
import { authService } from '../../services/auth'
import { PixelButton } from '../ui/PixelControls'

const copy = {
  login: ['Welcome back.', 'Log in to Career Co-Pilot.', 'Log In'],
  signup: ['Create an account.', 'Enter your details to get started.', 'Create Account'],
  reset: ['Reset password.', 'Enter the email address associated with your account.', 'Request reset link'],
}

function validate(values, mode) {
  const errors = {}
  if (mode === 'signup' && !values.fullName.trim()) errors.fullName = 'Enter your full name.'
  if (!values.email.trim()) errors.email = 'Enter your email address.'
  else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(values.email.trim())) errors.email = 'Enter a valid email address.'
  if (mode !== 'reset' && !values.password) errors.password = 'Enter your password.'
  else if (mode === 'signup' && values.password.length < 8) errors.password = 'Use at least 8 characters.'
  if (mode === 'signup' && !values.confirm) errors.confirm = 'Confirm your password.'
  else if (mode === 'signup' && values.confirm !== values.password) errors.confirm = 'Your passwords must match.'
  return errors
}

export default function AuthForm({ mode }) {
  const { login, signup: createAccount } = useAuth()
  const signup = mode === 'signup'
  const reset = mode === 'reset'
  const [values, setValues] = useState({ fullName: '', email: '', password: '', confirm: '', remember: false })
  const [attempted, setAttempted] = useState(false)
  const [status, setStatus] = useState('')
  const [pending, setPending] = useState(false)
  const errors = attempted ? validate(values, mode) : {}
  function field(name) {
    return { name, value: values[name], error: errors[name], onChange: event => {
      setValues({ ...values, [name]: event.target.value })
      setStatus('')
    } }
  }
  async function submit(event) {
    event.preventDefault()
    if (pending) return
    setAttempted(true)
    setStatus('')
    const firstError = Object.keys(validate(values, mode))[0]
    if (firstError) {
      event.currentTarget.elements.namedItem(firstError).focus()
      return
    }
    setPending(true)
    const email = values.email.trim()
    try {
      if (reset) await authService.resetPassword({ email })
      else if (signup) await createAccount({ fullName: values.fullName.trim(), email, password: values.password })
      else await login({ email, password: values.password, remember: values.remember })
    } catch (error) {
      setStatus(error.message)
    } finally {
      setPending(false)
    }
  }
  const [title, subtitle, action] = copy[mode]
  return <div className="auth-form-view">
    <h1 className="auth-title">{title}</h1><p className="auth-subtitle">{subtitle}</p>
    <form noValidate onSubmit={submit}>
      {signup && <AuthInput label="Full name" autoComplete="name" {...field('fullName')}/>}
      <AuthInput label="Email address" type="email" autoComplete="email" {...field('email')}/>
      {!reset && <PasswordInput label="Password" autoComplete={signup ? 'new-password' : 'current-password'} {...field('password')}/>}
      {signup && <PasswordInput label="Confirm password" autoComplete="new-password" {...field('confirm')}/>}
      {mode === 'login' && <div className="auth-options">
        <label><input type="checkbox" checked={values.remember} onChange={e=>setValues({...values, remember:e.target.checked})}/> Remember me</label>
        <Link to="/login?reset=1">Forgot password?</Link>
      </div>}
      <PixelButton type="submit" disabled={pending} className="auth-submit">{action}</PixelButton>
      <p className="auth-note" role="status">{status || 'Frontend preview · Authentication is not connected yet.'}</p>
    </form>
    <p className="auth-switch">{reset ? <Link to="/login">Back to Log In</Link> : signup ?
      <>Already have an account? <Link to="/login">Log In</Link></> :
      <>Don't have an account? <Link to="/signup">Sign Up</Link></>}</p>
  </div>
}
