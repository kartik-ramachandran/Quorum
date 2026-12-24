// A turn's state, built up from its events. Pure functions: tested with `node --test`.

export function emptyTurn(turn) {
  const r = turn.result || {};
  return {
    id: turn.id,
    question: turn.question,
    status: turn.status,
    stage: turn.status === 'running' ? 'answers' : null,
    members: [],
    answers: r.answers || [],
    reviews: r.reviews || [],
    standings: r.standings || [],
    verdict: r.verdict || null,
    usage: r.usage || null,
    seconds: r.seconds || null,
    error: r.error || null,
  };
}

function upsert(list, item, key) {
  const i = list.findIndex((x) => x[key] === item[key]);
  if (i === -1) return [...list, item];
  const copy = list.slice();
  copy[i] = item;
  return copy;
}

export function applyEvent(state, kind, data) {
  switch (kind) {
    case 'stage':
      return { ...state, stage: data.stage, members: data.stage === 'answers' ? data.models : state.members };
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
      return { ...emptyTurn({ id: state.id, question: state.question, status: data.status, result: data.result }) };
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
