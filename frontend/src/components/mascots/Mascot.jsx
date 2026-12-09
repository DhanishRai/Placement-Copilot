import { Head, Arm, Leg, ink, paper, lime } from './Character'
import { Laptop, Resume, Lens, Chart, MapProp, Compass, Trophy } from './Props'
import { Doodle } from './Doodle'

// Arms are drawn shoulder-to-elbow-to-wrist. Props live inside the gripping hand.
const arm = (upper, lower, hand, gesture, prop) => ({ upper, lower, hand, gesture, prop })
const leg = (curve, foot) => ({ curve, foot })
const planted = [
  leg('M229 250Q216 279 201 317','translate(201 317) scale(-1 1)'),
  leg('M268 251Q275 281 291 318','translate(291 318)'),
]
const leap = [
  leg('M230 243Q208 248 192 272T156 300','translate(156 300) rotate(33) scale(-1 1)'),
  leg('M268 249Q258 311 285 301Q300 299 315 286','translate(315 286) rotate(58)'),
]
const poses = {
  hero: {
    title: 'A graduate leaps out of a laptop, resume in hand.',
    box: '17 9 468 429', head: 'translate(252 186) rotate(-7)', legs: leap, back: <Laptop/>,
    arms: [
      arm('M169 207Q146 214 131 199','M131 199Q113 183 107 164','translate(107 164) rotate(-18)', 'grip', <Resume transform="translate(81 121) rotate(-17)"/>),
      arm('M335 192Q358 178 365 152','M365 152Q372 128 381 103','translate(381 103) rotate(19)', 'open'),
    ], accents: [['star',411,162,37],['speech',72,17,43],['arrow',419,256,41]],
  },
  confused: {
    title: 'The graduate scratches their head beneath two question marks.',
    box: '91 34 340 334', head: 'translate(244 190) rotate(6)', legs: planted,
    arms: [
      arm('M159 207Q126 217 132 245','M132 245Q135 265 168 260','translate(168 260) rotate(65)', 'grip'),
      arm('M326 218Q371 218 368 172','M368 172Q364 139 327 136','translate(327 136) rotate(-64)', 'point'),
    ], accents: [['question',99,67,48],['question',369,82,31]],
  },
  analyzing: {
    title: 'The graduate inspects a resume with a magnifying glass.',
    box: '84 40 366 325', head: 'translate(246 188) rotate(-7)', legs: planted,
    arms: [
      arm('M161 199Q115 204 123 229','M123 229Q128 245 140 234','translate(140 234) rotate(22)', 'grip', <Lens/>),
      arm('M327 201Q357 208 363 231','M363 231Q375 248 398 224','translate(398 224) rotate(85)', 'grip', <Resume transform="translate(364 203) rotate(9)"/>),
    ], accents: [['star',102,124,30]],
  },
  market: {
    title: 'The graduate points to a rising employment chart.',
    box: '76 44 424 323', head: 'translate(218 194) rotate(3)', back: <Chart/>,
    legs: [leg('M191 245Q174 276 162 317','translate(162 317) scale(-1 1)'),leg('M243 246Q248 279 257 317','translate(257 317)')],
    arms: [
      arm('M133 205Q111 213 108 230','M108 230Q105 247 119 259','translate(119 259) rotate(151)', 'grip'),
      arm('M295 205Q320 215 336 200','M336 200Q349 187 361 176','translate(361 176) rotate(44)', 'point'),
    ], accents: [['star',88,106,29]],
  },
  roadmap: {
    title: 'The graduate navigates with a folded map and pocket compass.',
    box: '35 36 405 332', head: 'translate(237 189) rotate(-3)', legs: [
      leg('M217 245Q215 275 182 295','translate(182 295) rotate(32) scale(-1 1)'),
      leg('M256 249Q263 286 283 314','translate(283 314)'),
    ],
    arms: [
      arm('M158 206Q141 233 114 242','M114 242Q85 249 67 223','translate(67 223) rotate(-35)', 'grip', <MapProp/>),
      arm('M317 203Q332 246 353 245','M353 245Q378 247 385 222','translate(385 222) rotate(68)', 'grip', <Compass/>),
    ], accents: [['star',374,125,22]],
  },
  celebration: {
    title: 'The graduate kicks up their heels and raises a trophy.',
    box: '44 36 403 316', head: 'translate(247 184) rotate(-6)', legs: leap,
    arms: [
      arm('M165 207Q135 216 124 196','M124 196Q116 185 121 157','translate(121 157) rotate(-13)', 'grip', <Trophy/>),
      arm('M325 200Q350 192 363 168','M363 168Q373 147 379 131','translate(379 131) rotate(18)', 'grip'),
    ], accents: [['star',390,59,35],['star',69,205,24],['star',338,46,19]],
  },
  footer: {
    title: 'The graduate peeks over a ledge with both gloves resting on it.',
    box: '55 50 380 205', head: 'translate(244 194) rotate(-2)', legs: planted,
    front: <path data-part="ledge" fill={lime} d="M59 260v-23q0-8 9-8h354q9 0 9 8v23"/>,
    arms: [
      arm('M159 201Q134 204 132 218','M132 218Q135 231 149 224','translate(149 224) rotate(167)', 'grip'),
      arm('M327 201Q353 202 353 218','M353 218Q349 232 335 224','translate(335 224) rotate(-164)', 'grip'),
    ], accents: [['star',380,145,24]],
  },
}

export const mascotNames = Object.keys(poses)

export function Mascot({ pose = 'hero', ref, title, ...props }) {
  const design = poses[pose]
  const [x, y, width, height] = design.box.split(' ')
  const label = title ?? design.title
  return <svg ref={ref} xmlns="http://www.w3.org/2000/svg" viewBox={design.box} role="img"
    aria-label={label} fill={paper} stroke={ink} strokeWidth="4" strokeLinecap="round" strokeLinejoin="round" {...props}>
    <title>{label}</title>
    <svg x={x} y={y} width={width} height={height} viewBox={design.box} overflow="hidden">
    {design.back && <g data-part="accessories">{design.back}</g>}
    <g data-part="body">
    {design.legs.map((limb,i)=><Leg key={i} side={i ? 'right' : 'left'} {...limb}/>)}
    <Head transform={design.head} pose={pose}/>
    {design.front && <g data-part="accessories">{design.front}</g>}
    {design.arms.map((limb,i)=><Arm key={i} side={i ? 'right' : 'left'} {...limb}
      prop={limb.prop && <g data-part="accessories">{limb.prop}</g>}/>)}
    </g>
    <g data-part="doodles">{design.accents.map(([name,x,y,size])=><g key={x}><Doodle name={name} x={x} y={y} width={size} height={size}/></g>)}</g>
    </svg>
  </svg>
}
