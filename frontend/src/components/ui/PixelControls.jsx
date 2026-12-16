import { Button } from './Primitives'

export function PixelButton({ variant = 'primary', className = '', ...props }) {
  return <Button className={`px-button px-button--${variant} ${className}`} {...props} />
}

export function PixelInput({ label, ...props }) {
  return <label className="px-field">{label}<input className="px-input" {...props} /></label>
}
