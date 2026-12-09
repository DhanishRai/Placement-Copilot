export function Section({ className = '', children, ...props }) {
  return <section className={`section-frame ${className}`} {...props}>{children}</section>
}

export function Heading({ as: Tag = 'h2', children, ...props }) {
  return <Tag className="display" {...props}>{children}</Tag>
}

export function Label({ children }) {
  return <span className="label">{children}</span>
}

export function Button({ children, href, ...props }) {
  return href ? <a className="button" href={href} {...props}>{children}</a> :
    <button type="button" className="button" {...props}>{children}</button>
}
