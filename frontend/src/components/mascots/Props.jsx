import { ink, lime, paper } from './Character'

export function Resume({ transform }) {
  return <g data-part="resume" transform={transform} fill={paper}>
    <path d="M-38-61h61l16 17v104h-77Z"/>
    <path fill="#e7dfec" d="M23-61v17h16"/>
    <text x="-29" y="-37" fontFamily="Arial,sans-serif" fontSize="14" fontWeight="900" fill={ink} stroke="none">RESUME</text>
    <path fill={lime} strokeWidth="2" d="M-28-27h25v23h-25Z"/>
    <circle cx="-15" cy="-20" r="4" fill={ink} stroke="none"/>
    <path fill={ink} stroke="none" d="M-24-7q6-17 17 0Z"/>
    <path fill="none" strokeWidth="3" d="M5-24h24M5-16h17M5-8h21M-7 10h34M-7 17h24M-7 32h34M-7 39h20"/>
    { [7,29].map(y=><g key={y} transform={`translate(-28 ${y})`} strokeWidth="2"><path fill={lime} d="M0 0h13v13H0Z"/><path fill="none" d="m2 5 4 4 10-12"/></g>) }
  </g>
}

export function Laptop() {
  return <g data-part="laptop">
    <path fill={ink} d="m99 349 16-147q2-10 13-10l265 12q14 0 12 15l-17 143-63 55-254-19q-9-1-6-10Z"/>
    <path fill={lime} d="m99 348 15-149q1-12 14-12l263 12q13 1 12 13l-16 147Z"/>
    <path fill="#ddd1e8" d="m114 335 14-132 261 12-15 131Z"/>
    <path fill={paper} stroke="none" d="m118 329 68-121 21 1-69 121Zm42 2 67-122 8 1-67 121Z"/>
    <path fill={lime} d="m99 348 287 11-59 62q-4 4-12 3L64 402q-7-1-6-9l1-7Z"/>
    <path fill={paper} d="m99 345 288 12-64 55-263-20Z"/>
    <g transform="matrix(1,.065,-.88,.72,115,352)" fill={ink} strokeWidth="1">
      {[0,1,2].map(row=>Array.from({length:10},(_,col)=><rect key={row+'-'+col} x={col*24} y={row*12} width="18" height="8" rx="1.5"/>))}
    </g>
    <path fill="#e7dfec" strokeWidth="2" d="m191 385 58 4-12 10-58-5Z"/>
  </g>
}

export function Lens() {
  return <g data-part="magnifying-glass" transform="translate(171 175) rotate(31)">
    <path fill={ink} d="M-6 29h12v53q-6 9-12 0Z"/>
    <path fill={lime} fillRule="evenodd" d="M0-35a35 35 0 1 1 0 70 35 35 0 1 1 0-70Zm0 8a27 27 0 1 0 0 54 27 27 0 1 0 0-54Z"/>
    <circle r="27" fill={paper} fillOpacity=".22" stroke="none"/>
    <path d="M-19 0q2-16 15-19m14 37 6-5" fill="none" stroke={paper} strokeWidth="5"/>
  </g>
}

export function Chart() {
  return <g data-part="employment-chart" transform="translate(337 80) rotate(4)">
    <path fill="#e7dfec" d="m61 160-17 82m20-78 25 75"/>
    <rect x="0" y="0" width="142" height="166" rx="5" fill={paper}/>
    <path fill="none" strokeWidth="2" d="M13 29h116m-116 118h115"/>
    <text x="12" y="20" fontFamily="Arial,sans-serif" fontSize="12" fontWeight="900" fill={ink} stroke="none">EMPLOYMENT</text>
    <g fill={lime} data-part="bars"><path d="M18 139v-25h20v25Z"/><path d="M54 139V99h20v40Z"/><path d="M90 139V83h20v56Z"/></g>
    <path fill="none" d="m18 95 34-25 16 6 46-36m-18 2 19-3-3 20"/>
  </g>
}

export function MapProp() {
  return <g data-part="folded-map" transform="translate(106 205) rotate(-14)">
    <path fill={lime} d="m-48-43 35 10 32-11 31 9v88l-32-10-31 10-35-10Z"/>
    <path fill="#dcffab" strokeWidth="2" d="m-13-33 32-11v87l-32 10Z"/>
    <path fill="none" strokeWidth="3" strokeDasharray="4 7" d="M-37 24q11-31 30-7t26 1q8-8 8-23"/>
    <path fill={paper} d="M15-17q1-16 15-14 13 2 9 15L27 1Z"/><circle cx="28" cy="-19" r="4" fill={ink} stroke="none"/>
  </g>
}

export function Compass() {
  return <g data-part="compass" transform="translate(384 192) rotate(12)">
    <circle cy="-39" r="6" fill="none"/><circle r="34" fill={lime}/><circle r="27" fill={paper} strokeWidth="2.5"/>
    <path fill={ink} d="m12-17-4 22-22 13 7-22Z"/><path fill={lime} strokeWidth="2" d="m12-17-4 22-15-9Z"/>
    <path fill="none" strokeWidth="2" d="M0-23v3m0 40v3m-23-23h3m40 0h3"/>
  </g>
}

export function Trophy() {
  return <g data-part="trophy" transform="translate(120 112) rotate(-13)" fill={lime}>
    <path d="M-28-25q-40-12-34 14 5 23 41 24l-4-9q-21-4-25-16-3-11 20-4Zm55 0q40-12 34 14-5 23-41 24l3-9q22-4 26-16 3-11-20-4Z"/>
    <path d="M-34-32q31-5 68 0l-4 28Q26 19 7 23L6 46l17 7v9h-47v-9l18-7-1-23Q-29 18-32-4Z"/>
    <path fill={paper} d="m0-21 5 10 11 1-8 8 2 11L0 4l-10 5 2-11-8-8 11-1Z"/>
    <path d="m-26-24 2 14" fill="none" stroke={paper} strokeWidth="3"/>
  </g>
}
