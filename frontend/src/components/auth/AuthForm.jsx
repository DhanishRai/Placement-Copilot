import { useEffect, useRef, useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { AuthInput, PasswordInput } from './AuthFields'
import { useAuth } from '../../auth/AuthProvider'
import { PixelButton } from '../ui/PixelControls'

const copy = {
  login: ['Welcome back.', 'Log in to Career Co-Pilot.', 'Log In'],
  signup: ['Create an account.', 'Enter your details to get started.', 'Create Account'],
  reset: ['Reset password.', 'Enter the email address associated with your account.', 'Request reset link'],
}

function validate(values, mode) {
  const errors = {}
  if (mode === 'signup' && !values.fullName.trim()) errors.fullName = 'Enter your full name.'
  else if (mode === 'signup' && ([...values.fullName.trim()].length > 200 || /\p{Cc}/u.test(values.fullName.trim()))) errors.fullName = 'Use a name of up to 200 characters without control characters.'
  if (!values.email.trim()) errors.email = 'Enter your email address.'
  else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(values.email.trim())) errors.email = 'Enter a valid email address.'
  if (mode !== 'reset' && !values.password) errors.password = 'Enter your password.'
  else if (mode === 'signup' && [...values.password].length < 8) errors.password = 'Use at least 8 characters.'
  else if ([...values.password].length > 128) errors.password = 'Use at most 128 characters.'
  if (mode === 'signup' && !values.confirm) errors.confirm = 'Confirm your password.'
  else if (mode === 'signup' && values.confirm !== values.password) errors.confirm = 'Your passwords must match.'
  return errors
}

export default function AuthForm({ mode }) {
  const { login, signup: createAccount } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const request = useRef(null)
  useEffect(() => () => request.current?.abort(), [])
  const signup = mode === 'signup'
  const reset = mode === 'reset'
  const [values, setValues] = useState({ fullName: '', email: '', password: '', confirm: '' })
  const [attempted, setAttempted] = useState(false)
  const [status, setStatus] = useState(mode === 'login' && location.state?.registered ? 'Account created. Log in to continue.' : '')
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
    if (request.current || reset) return
    setAttempted(true)
    setStatus('')
    const firstError = Object.keys(validate(values, mode))[0]
    if (firstError) {
      event.currentTarget.elements.namedItem(firstError).focus()
      return
    }
    const controller = new AbortController()
    request.current = controller
    setPending(true)
    const email = values.email.trim()
    try {
      if (signup) {
        await createAccount({ fullName: values.fullName.trim(), email, password: values.password }, controller.signal)
        if (!controller.signal.aborted) navigate('/login', { replace: true, state: { registered: true } })
      } else {
        await login({ email, password: values.password }, controller.signal)
      }
    } catch (error) {
      if (!controller.signal.aborted) setStatus(error.message)
    } finally {
      request.current = null
      if (!controller.signal.aborted) setPending(false)
    }
  }
  const [title, subtitle, action] = copy[mode]
  return <div className="auth-form-view">
    <h1 className="auth-title">{title}</h1><p className="auth-subtitle">{subtitle}</p>
    <form aria-busy={pending} noValidate onSubmit={submit}>
      {signup && <AuthInput label="Full name" autoComplete="name" {...field('fullName')}/>}
      <AuthInput label="Email address" type="email" autoComplete="email" {...field('email')}/>
      {!reset && <PasswordInput label="Password" autoComplete={signup ? 'new-password' : 'current-password'} {...field('password')}/>}
      {signup && <PasswordInput label="Confirm password" autoComplete="new-password" {...field('confirm')}/>}
      {mode === 'login' && <div className="auth-options">
        <label title="This session ends on refresh"><input type="checkbox" disabled /> Remember me (unavailable)</label>
        <Link to="/login?reset=1">Forgot password?</Link>
      </div>}
      <PixelButton type="submit" disabled={pending || reset} className="auth-submit">{pending ? (signup ? 'Creating account...' : 'Logging in...') : action}</PixelButton>
      <p className="auth-note" role="status">{reset ? 'Password reset is currently unavailable.' : status}</p>
    </form>
    <p className="auth-switch">{reset ? <Link to="/login">Back to Log In</Link> : signup ?
      <>Already have an account? <Link to="/login">Log In</Link></> :
      <>Don't have an account? <Link to="/signup">Sign Up</Link></>}</p>
  </div>
}
