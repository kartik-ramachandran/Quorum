import { shortName } from '../turnState.js';
import { hue } from './Bits.jsx';

// The live orbit: the logo come alive. The core is the orchestrator, the ring is the team. While a question
// runs, pulses stream out to the members being consulted, each node lights up as it thinks and settles when
// it answers, arcs flow between members during peer review, and the answer sparks out along the tail.
const C = 200;
const R = 132;

function at(deg, r = R) {
  const a = (deg * Math.PI) / 180;
  return [C + r * Math.cos(a), C + r * Math.sin(a)];
}

// Members sit round the ring, leaving the lower right open for the tail (as in the logo).
function angles(n) {
  if (n <= 1) return [-90];
  const start = 100, span = 290;
  return Array.from({ length: n }, (_, i) => start + (span * i) / (n - 1));
}

export function memberStates(turn, team) {
  const models = [...new Set([...team, ...turn.answers.map((a) => a.model), ...turn.plan.flatMap((p) => (p.tasks || []).map((t) => t.member))])];
  const round = turn.round || 1;
  const state = {};
  for (const m of models) state[m] = 'idle';
  for (const a of turn.answers) state[a.model] = a.ok ? 'answered' : 'failed';
  if (turn.status === 'running') {
    if (turn.stage === 'answers') {
      for (const m of turn.members) {
        const mine = turn.answers.find((a) => a.model === m && (a.round || 1) === round);
        state[m] = mine ? (mine.ok ? 'answered' : 'failed') : 'asked';
      }
    }
    if (turn.stage === 'reviews') {
      for (const m of turn.members) {
        const done = turn.reviews.some((r) => r.reviewer === m && (r.round || 1) === round);
        state[m] = done ? 'answered' : 'reviewing';
      }
    }
  }
  return { models, state };
}

export default function Orbit({ turn, team, size = 220, idle = false, label = true }) {
  const { models, state } = idle ? { models: team, state: Object.fromEntries(team.map((m) => [m, 'idle'])) } : memberStates(turn, team);
  const deg = angles(models.length);
  const pos = Object.fromEntries(models.map((m, i) => [m, at(deg[i])]));
  const stage = idle ? 'idle' : turn.status === 'running' ? turn.stage || 'plan' : 'done';
  const thinking = stage === 'plan' || stage === 'verdict';
  const answered = !idle && !!turn.verdict;
  const reviewing = models.filter((m) => state[m] === 'reviewing' || (stage === 'reviews' && state[m] === 'answered' && turn.members.includes(m)));
  const [tx, ty] = at(42, R - 26);
  const tail = `M${tx},${ty} Q${at(46, R + 26).join(',')} 348,348`;

  return (
    <svg className={`orbit stage-${stage}${idle ? ' idle' : ''}`} width={size} height={size} viewBox="0 0 400 400" role="img"
      aria-label={idle ? 'Your team' : `Progress: ${stage}`}>
      <defs>
        <linearGradient id="o-ring" x1="40" y1="60" x2="370" y2="370" gradientUnits="userSpaceOnUse">
          <stop offset="0" stopColor="#8f7dff" /><stop offset=".55" stopColor="#ff5fb3" /><stop offset="1" stopColor="#ffc76b" />
        </linearGradient>
        <radialGradient id="o-core" cx="50%" cy="42%" r="60%">
          <stop offset="0" stopColor="#ffffff" /><stop offset=".45" stopColor="#d8d0ff" /><stop offset="1" stopColor="#7c6cff" />
        </radialGradient>
        <radialGradient id="o-halo" cx="50%" cy="50%" r="50%">
          <stop offset="0" stopColor="#8f7dff" stopOpacity=".55" /><stop offset="1" stopColor="#8f7dff" stopOpacity="0" />
        </radialGradient>
        <radialGradient id="o-spark" cx="50%" cy="50%" r="50%">
          <stop offset="0" stopColor="#fff8e6" /><stop offset=".5" stopColor="#ffd27a" /><stop offset="1" stopColor="#ff9f4a" stopOpacity="0" />
        </radialGradient>
        <filter id="o-glow" x="-50%" y="-50%" width="200%" height="200%">
          <feGaussianBlur stdDeviation="7" result="b" /><feMerge><feMergeNode in="b" /><feMergeNode in="SourceGraphic" /></feMerge>
        </filter>
      </defs>

      <circle cx={C} cy={C} r={R + 44} className="o-field" />
      <g className="o-spin">
        <path d={`M${at(60).join(',')} A${R},${R} 0 1 1 ${at(28 + 360).join(',')}`} className="o-ring" stroke="url(#o-ring)" filter="url(#o-glow)" />
      </g>
      <path d={tail} className={`o-tail${answered ? ' on' : ''}`} stroke="url(#o-ring)" />

      {/* the orchestrator's lines to each member */}
      {models.map((m) => {
        const [x, y] = pos[m];
        const s = state[m];
        return <line key={`l-${m}`} x1={C} y1={C} x2={x} y2={y} className={`o-link ${s}`} />;
      })}
      {/* peer review: arcs between the members reviewing */}
      {reviewing.length > 1 && reviewing.flatMap((a, i) => reviewing.slice(i + 1).map((b) => {
        const [x1, y1] = pos[a], [x2, y2] = pos[b];
        return <path key={`r-${a}-${b}`} d={`M${x1},${y1} Q${C},${C} ${x2},${y2}`} className="o-review" />;
      }))}

      <circle cx={C} cy={C} r="78" fill="url(#o-halo)" className={`o-halo${thinking ? ' busy' : ''}`} />
      <circle cx={C} cy={C} r="30" fill="url(#o-core)" filter="url(#o-glow)" className={`o-core${thinking ? ' busy' : ''}`} />

      {models.map((m) => {
        const [x, y] = pos[m];
        const s = state[m];
        const [lx, ly] = at(deg[models.indexOf(m)], R + 34);
        return (
          <g key={m} className={`o-node ${s}`} style={{ '--h': hue(m) }}>
            <circle cx={x} cy={y} r="22" className="o-ping" />
            <circle cx={x} cy={y} r="15" className="o-bead-back" />
            <circle cx={x} cy={y} r="9.5" className="o-bead" />
            {label && <text x={lx} y={ly + 4} textAnchor={lx < C - 20 ? 'end' : lx > C + 20 ? 'start' : 'middle'} className="o-label">{shortName(m)}</text>}
          </g>
        );
      })}

      <circle cx="348" cy="348" r="34" fill="url(#o-spark)" className={`o-spark${answered ? ' on' : ''}`} />
      <circle cx="348" cy="348" r="9" className={`o-spark-dot${answered ? ' on' : ''}`} />
    </svg>
  );
}
