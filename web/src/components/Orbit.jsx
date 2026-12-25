import { shortName } from '../turnState.js';
import { hue } from './Bits.jsx';

// The live orbit: the orchestrator at the centre, the team on the ring. While a question runs, a line flows
// to each member being consulted, the member's node pulses while it thinks and settles when it answers, and
// arcs flow between members during peer review.
const C = 200;
const R = 132;

function at(deg, r = R) {
  const a = (deg * Math.PI) / 180;
  return [C + r * Math.cos(a), C + r * Math.sin(a)];
}

// Members sit round the ring, leaving the lower right open for the tail (as in the logo).
function angles(n) {
  return Array.from({ length: Math.max(n, 1) }, (_, i) => -90 + (360 * i) / Math.max(n, 1));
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

  return (
    <svg className={`orbit stage-${stage}${idle ? ' idle' : ''}`} width={size} height={size} viewBox="-80 -10 560 420" role="img"
      aria-label={idle ? 'Your team' : `Progress: ${stage}`}>

      <circle cx={C} cy={C} r={R} className="o-ring" />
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

      <circle cx={C} cy={C} r="34" className={`o-core-ring${thinking ? ' busy' : ''}`} />
      <circle cx={C} cy={C} r="22" className={`o-core${answered ? ' done' : ''}`} />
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

    </svg>
  );
}
