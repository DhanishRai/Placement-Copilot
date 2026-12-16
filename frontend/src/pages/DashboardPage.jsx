import { Link, useOutletContext } from 'react-router-dom'
import { ChevronRight } from 'lucide-react'
import { workspacePages } from '../components/dashboard/workspacePages'

export default function DashboardPage({ page }) {
  const { base } = useOutletContext()
  return <>
    <header className="ds-page-head"><h1>{page.title}</h1>
      <p>{page.path ? page.description : 'Your career preparation workspace.'}</p>
    </header>
    {page.path ? <section className="ds-placeholder"><page.icon aria-hidden="true" />
      <h2>Module placeholder</h2><p>The {page.title} module is awaiting implementation.</p>
      <Link to={base}>Back to overview</Link>
    </section> : <section aria-labelledby="sections-title"><h2 id="sections-title">Workspace sections</h2>
      <ul className="ds-directory">{workspacePages.slice(1).map(({ path, title, icon: Icon, description }) =>
        <li key={path}><Link to={base + '/' + path}><Icon /><div><strong>{title}</strong><p>{description}</p></div><ChevronRight /></Link></li>)}</ul>
    </section>}
  </>
}
