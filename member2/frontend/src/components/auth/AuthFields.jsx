import { useState } from 'react'
import { Eye, EyeOff } from 'lucide-react'

export function AuthInput({ name, label, error, children, ...props }) {
  return <div className="auth-field">
    <label htmlFor={name}>{label}</label>
    <div className="auth-control">
      <input id={name} name={name} required aria-invalid={Boolean(error)}
        aria-describedby={error ? name + '-error' : undefined} {...props}/>
      {children}
    </div>
    {error && <p className="field-error" id={name + '-error'}>{error}</p>}
  </div>
}

export function PasswordInput({ label, ...props }) {
  const [visible, setVisible] = useState(false)
  return <AuthInput label={label} type={visible ? 'text' : 'password'} {...props}>
    <button type="button" className="visibility-toggle" aria-label={`${visible ? 'Hide' : 'Show'} ${label.toLowerCase()}`}
      aria-controls={props.name} onClick={() => setVisible(!visible)}>
      {visible ? <EyeOff size={19}/> : <Eye size={19}/>}
    </button>
  </AuthInput>
}
