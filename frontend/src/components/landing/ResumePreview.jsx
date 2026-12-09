import { useRef, useState } from 'react'
import { ChevronDown, FileText } from 'lucide-react'
import { Button, Heading } from '../ui/Primitives'

const examples = {
  'Data Analyst': ['SQL', 'Power BI', 'Statistics'],
  'Data Scientist': ['Python', 'Statistics', 'Model evaluation'],
  'Machine Learning Engineer': ['Model serving', 'Testing', 'Monitoring'],
  'Software Developer': ['Git', 'API design', 'Testing'],
}
const stages = ['Weeks 1–3', 'Weeks 4–6', 'Weeks 7–8']

function SampleReport({ role, reportRef }) {
  const skills = examples[role]
  return <article className="sample-report" tabIndex="-1" ref={reportRef} aria-labelledby="report-heading">
    <div className="report-heading"><h3 id="report-heading">Sample career report</h3><span>Sample data</span></div>
    <p className="report-role"><span>Target role</span><strong>{role}</strong></p>
    <dl className="report-metrics">
      <div><dt>Skill match</dt><dd>72%</dd></div>
      <div><dt>Missing skills</dt><dd>5</dd></div>
      <div><dt>Learning roadmap</dt><dd>8 weeks</dd></div>
    </dl>
    <div className="match-track" aria-hidden="true"><span/></div>
    <h4>Recommended skills</h4>
    <ul className="skill-tags">{skills.map(skill => <li key={skill}>{skill}</li>)}</ul>
    <h4>Roadmap preview</h4>
    <ol className="sample-timeline">{skills.map((skill, i) => <li key={stages[i]}><small>{stages[i]}</small><b>{skill}</b></li>)}</ol>
  </article>
}

export default function ResumePreview() {
  const [format, setFormat] = useState('PDF')
  const [role, setRole] = useState('Data Analyst')
  const [reportRole, setReportRole] = useState(role)
  const [status, setStatus] = useState('')
  const report = useRef(null)
  function showReport(event) {
    event.preventDefault()
    setReportRole(role)
    setStatus(`Showing the ${role} example with the sample ${format} resume.`)
    report.current.focus()
  }
  return <section className="resume-preview" id="resume" tabIndex="-1" aria-labelledby="preview-title">
    <header><Heading id="preview-title">RESUME ANALYSIS PREVIEW.</Heading><p>Try a sample resume and explore a career report for your target role.</p></header>
    <div className="preview-sheet">
      <form className="preview-form" onSubmit={showReport}>
        <fieldset className="min-w-0"><legend>Resume upload</legend>
          <div className="sample-drop" onDragOver={e=>e.preventDefault()} onDrop={e=>{e.preventDefault();setStatus('Choose PDF or DOCX to use a built-in sample resume.')}}>
            <FileText aria-hidden="true" size={32}/><strong>sample-resume.{format.toLowerCase()}</strong>
            <span>Choose a built-in sample file</span>
            <div className="format-options">{['PDF','DOCX'].map(type=><label key={type}><input type="radio" name="format" value={type} checked={format===type} onChange={()=>{setFormat(type);setStatus('')}}/><span>{type}</span></label>)}</div>
          </div>
        </fieldset>
        <label className="role-label" htmlFor="target-role">Target career role</label>
        <div className="role-select"><select id="target-role" value={role} onChange={e=>{setRole(e.target.value);setStatus('')}}>{Object.keys(examples).map(name=><option key={name}>{name}</option>)}</select><ChevronDown aria-hidden="true" size={18}/></div>
        <Button type="submit">Analyze Resume</Button>
        <p role="status" className="preview-status">{status}</p>
      </form>
      <SampleReport role={reportRole} reportRef={report}/>
    </div>
  </section>
}
