// Left and right are named from the viewer's perspective throughout the rig.
export const ink = '#19151b'
export const lime = '#9af51b'
export const paper = '#fff'
const shade = '#e7dfec'

function Cap() {
  return <g data-part="graduation-cap">
    <path fill={ink} d="m-103-90 82-41q5-3 11-1l97 31q5 2 0 5L4-54Z"/>
    <path fill="none" stroke={paper} strokeWidth="3" d="m-93-91 75-34 87 27"/>
    <path fill={ink} d="m-57-64 6-26q36-22 75-9l16 27q-48-16-97 8Z"/>
    <path fill="none" stroke={paper} strokeWidth="3" d="m-49-75 4-13q31-17 63-10l11 13"/>
    <g data-part="tassel">
      <path fill="none" d="m79-97 5 28"/>
      <path fill={lime} d="M81-70q-5 2-3 8-12 18-2 22 8 5 15-3 4-7-5-20 1-7-5-7Z"/>
      <path fill="none" strokeWidth="2" d="m83-57-3 9"/>
    </g>
  </g>
}

export function Head({ pose = '', transform }) {
  return <g data-part="head" transform={transform}>
    <g data-part="face-rig">
    <g fill={paper}>
      <path d="M-76-8q-15-17-29-4-15 18 3 30 13 9 30-1m155-24q19-17 30-1 10 19-8 29-15 8-28-5"/>
      <path fill="none" strokeWidth="3" d="M-98 2q8-7 13 2 3 7-4 8m182-9q8-8 12 1 1 7-6 8"/>
      <path d="M-88-12c3-41 36-73 86-74 51-3 85 25 91 66 8 49-27 85-79 90-52 6-98-22-98-67Z"/>
      <path fill={shade} stroke="none" d="M-80 11q15 49 73 52 52 4 85-42-18 44-66 48-70 8-92-58Z"/>
    </g>
    <g data-part="eyes">
      <path fill="none" d={pose==='confused' ? 'M-57-38q7-8 22-2m52-3q6-19 20-14' : 'M-57-40q7-15 20-9m51-2q9-14 22-6'}/>
      <path fill={ink} d="m-86-23 22 2q21-4 48-3l13 3q15-6 49-9l22-5 2 7-13 6q0 34-24 36C13 16 8 2 3-10l-10 2q-1 27-24 29-22 2-30-30l-23-7Z"/>
      <path fill="none" stroke={paper} strokeWidth="3" d="m-49-14 7 12m1-14 4 6m57-11 9 15m0-17 5 8"/>
    </g>
    <g data-part="mouth">
      {pose==='confused' ? <><path fill={ink} d="M-24 43q15-27 39-14 6 4 4 10-2 4-9 0-18-8-34 4Z"/><path fill="none" strokeWidth="2.5" d="m-24 47 7-3"/></> :
        <><path fill={ink} d="M-30 28q16 6 39-4 17-9 20 2 4 18-15 28-26 12-44-26Z"/>
          <path fill={paper} stroke="none" d="M-23 33q17 4 43-7-5 9-19 13-14 4-24-6Z"/>
          <path fill={lime} stroke="none" d="M-5 49q10-14 26-12-9 17-26 12Z"/>
          <path fill="none" strokeWidth="2.5" d="m-36 29 6-5"/></>}
    </g>
    <g data-part="accessories"><Cap/></g>
    </g>
  </g>
}

function Tube({ d, joint }) {
  return <><path d={d} fill="none" strokeWidth="17" strokeLinecap={joint ? 'butt' : 'round'}/>
    <path d={d} fill="none" stroke={paper} strokeWidth="9"/></>
}

function Glove({ gesture }) {
  return <g fill={paper}>
    {gesture==='point' ? <>
      <path d="M-10 8q-8-8-4-18l0-24q0-7 6-8 6 0 6 8l1 14q4-8 10-5 6-4 10 2 10-1 10 9 1 13-15 22Z"/>
      <path fill="none" strokeWidth="2.5" d="m2-17 1 9m7-11 2 9m7-7 1 7"/>
    </> : gesture==='grip' ? <>
      <path d="M-11 8q-10-2-12-12-3-13 9-16 10-11 23-7 12 4 10 13 7 8-1 15-6 5-16 4Z"/>
      <path fill="none" strokeWidth="3" d="M-14-16q10-6 18-4m-19 13q10-6 18-4m8-6q-9-1-10 5-1 5 8 5"/>
    </> : <>
      <path d="M-11 7q-10-7-10-19-1-8 4-11l4 8-3-20q-1-7 5-8 5 0 7 13l1-15q0-7 6-7 6 1 6 8v16l5-14q2-7 7-5 6 3 2 13l-5 15q9-10 14-5 4 4-3 12Q17 6 8 10Z"/>
      <path fill="none" strokeWidth="2.5" d="M-8-12q12-1 15 8"/>
    </>}
    <path fill={shade} d="M-14 5q11 4 23 1l2 8q-13 6-26-1Z"/>
  </g>
}

export function Arm({ side, upper, lower, hand, gesture = 'grip', prop }) {
  return <g data-part={side+'-arm'}>
    <Tube d={upper}/>
    <g data-part={side+'-forearm'}><Tube d={lower} joint/>
      <g data-part={side+'-hand'}>
        {prop}
        <g transform={hand}><Glove gesture={gesture}/></g>
      </g>
    </g>
  </g>
}

export function Leg({ side, curve, foot }) {
  return <g data-part={side+'-leg'}>
    <Tube d={curve}/>
    <g data-part={side+'-foot'} transform={foot}>
      <path fill={ink} d="M-10-6q-13 1-13 16l-1 11q0 11 17 13l38 1q19 0 17-12-1-14-17-17-10-2-18 2L8-4Z"/>
      <path fill={paper} d="M-23 21q28 11 70 2l1 7q-19 13-61 5-12-3-10-14Z"/>
      <path fill={paper} d="M-14-9Q-2-16 10-8q7 9-1 14-11 5-23-3-6-4 0-12Z"/>
      <path fill="none" stroke={paper} strokeWidth="2.5" d="M17 13q13-5 22 4"/>
      <path fill="none" stroke={lime} strokeWidth="3" d="m4 13-4 4m11-3-4 4"/>
    </g>
  </g>
}
