import { ink, paper, lime } from './Character'

const shapes = {
  star: <path fill={paper} d="M31 4q2 19 10 22 6 4 18 5-19 5-23 14-3 7-5 15-1-18-11-24Q13 32 4 31q17-3 22-12Z"/>,
  arrow: <path fill={lime} d="M5 47q23-1 35-25l-10-3L56 8l1 28-9-6Q32 58 5 47Z"/>,
  checkmark: <path fill={lime} d="m5 32 9-9 12 12L50 7l9 9-33 39Z"/>,
  question: <><path fill={lime} d="M12 20Q12 6 29 5q20-2 22 13 2 10-11 17-6 3-6 10H22q-2-13 9-19 9-5 5-10-6-5-11 5Z"/><circle fill={lime} cx="28" cy="55" r="6"/></>,
  speech: <><path fill={paper} d="M5 26Q4 7 28 6q28-3 31 17 3 16-16 22l6 12-18-10Q6 48 5 26Z"/><path fill="none" d="m19 27 5 4m7-15 2 10m13-7-5 7"/></>,
  books: <><path fill={lime} d="m4 35 34-13 22 10-1 11-35 15L4 47Z"/><path fill={paper} d="m24 47 35-15-1 10-34 15Z"/><path fill={paper} d="M8 20 39 7l19 9-1 11-31 14-18-9Z"/><path fill={lime} d="m8 20 30-13 20 9-32 14Z"/><path fill="none" strokeWidth="2" d="m29 33 22-10m-24 29 25-11"/></>,
  'graduation-cap': <><path fill={ink} d="m17 30 1 12q14 9 31-1V28Z"/><path fill={ink} d="m3 24 30-15 28 13-29 16Z"/><path stroke={paper} strokeWidth="2" fill="none" d="m11 23 22-10 17 8"/><path fill="none" d="m55 25 1 17"/><path fill={lime} d="m55 38-4 12q5 5 11-1l-4-11Z"/></>,
}
export const doodleNames = Object.keys(shapes)
export function Doodle({ name, ...props }) {
  return <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" fill="none" stroke={ink} strokeWidth="3.5" strokeLinejoin="round" strokeLinecap="round" aria-hidden="true" {...props}>{shapes[name]}</svg>
}
