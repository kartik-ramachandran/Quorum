// A turn's state, built up from its events. Pure functions: tested with `node --test`.

export function emptyTurn(turn) {
  const r = turn.result || {};
  return {
    id: turn.id,
    question: turn.question,
    attachments: turn.attachments || [],
    status: turn.status,
    mode: r.mode || 'council',
    stage: null,
    round: 1,
    members: [],
    plan: r.plan || [],
    answers: r.answers || [],
    reviews: r.reviews || [],
    standings: r.standings || [],
    verdict: r.verdict || null,
    usage: r.usage || null,
    seconds: r.seconds || null,
    error: r.error || null,
  };
}

const keyOf = (item, key) => item.id || item[key];

function upsert(list, item, key) {
  const i = list.findIndex((x) => keyOf(x, key) === keyOf(item, key));
  if (i === -1) return [...list, item];
  const copy = list.slice();
  copy[i] = item;
  return copy;
}

export function applyEvent(state, kind, data) {
  switch (kind) {
    case 'stage':
      return { ...state, stage: data.stage, round: data.round || state.round, mode: data.stage === 'plan' ? 'orchestrated' : state.mode,
        members: data.stage === 'answers' ? data.models : state.members };
    case 'plan':
      return { ...state, mode: 'orchestrated', plan: upsert(state.plan, { ...data, id: `plan:${data.round}` }, 'id') };
    case 'answer':
      return { ...state, answers: upsert(state.answers, data, 'model') };
    case 'review':
      return { ...state, reviews: upsert(state.reviews, data, 'reviewer') };
    case 'standings':
      return { ...state, standings: data.standings };
    case 'verdict':
      return { ...state, verdict: data, stage: 'done' };
    case 'usage':
      return { ...state, usage: data.usage, seconds: data.seconds };
    case 'failed':
      return { ...state, error: data.error, status: 'failed' };
    case 'snapshot':
      return { ...emptyTurn({ id: state.id, question: state.question, attachments: state.attachments, status: data.status, result: data.result }) };
    case 'end':
      return { ...state, status: data.status, stage: null };
    default:
      return state;
  }
}

export function shortName(model) {
  return String(model || '').split('/').pop();
}

export function provider(model) {
  return String(model || '').split('/')[0];
}

export function money(cost) {
  if (!cost) return '$0.00';
  return cost < 0.01 ? `$${cost.toFixed(4)}` : `$${cost.toFixed(2)}`;
}
