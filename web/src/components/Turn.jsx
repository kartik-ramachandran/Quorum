import { useEffect, useState } from 'react';
import { onSpeaking, speak, stop } from '../speaker.js';
import { size } from './Composer.jsx';
import { Icon, Markdown, ModelDot, ModelName, Spinner } from './Bits.jsx';
import { money, shortName } from '../turnState.js';
import Orbit from './Orbit.jsx';

const STAGES = {
  orchestrated: [['plan', 'Deciding'], ['answers', 'Consulting'], ['reviews', 'Peer review'], ['verdict', 'Answer']],
  council: [['answers', 'Answers'], ['reviews', 'Peer review'], ['verdict', 'Verdict']],
};

function Tracker({ turn }) {
  const stages = STAGES[turn.mode] || STAGES.council;
  const order = stages.map(([k]) => k);
  const used = (k) => k !== 'reviews' || turn.reviews.length > 0 || turn.stage === 'reviews';
  return (
    <ol className="tracker" aria-label="Progress">
      {stages.filter(([k]) => turn.status === 'running' || used(k)).map(([key, label]) => {
        const live = turn.status === 'running' && turn.stage === key;
        const done = turn.status !== 'running' || (turn.stage && order.indexOf(key) < order.indexOf(turn.stage));
        return (
          <li key={key} className={`${live ? 'live' : ''} ${done && !live ? 'done' : ''}`}>
            <span className="tick">{live ? <Spinner /> : done ? <Icon name="check" size={12} /> : null}</span>
            {label}{live && turn.mode === 'orchestrated' && turn.round > 1 ? ` · round ${turn.round}` : ''}
          </li>
        );
      })}
    </ol>
  );
}

function Reasoning({ text }) {
  const [open, setOpen] = useState(false);
  if (!text) return null;
  return (
    <div className="reasoning">
      <button type="button" className="link" onClick={() => setOpen(!open)} aria-expanded={open}>
        <Icon name="brain" size={14} /> {open ? 'Hide reasoning' : 'Show reasoning'}
      </button>
      {open && <div className="reasoning-text"><Markdown>{text}</Markdown></div>}
    </div>
  );
}

function Tabs({ items, render, empty }) {
  const [current, setCurrent] = useState(0);
  if (!items.length) return <p className="muted small">{empty}</p>;
  const i = Math.min(current, items.length - 1);
  return (
    <div className="tabs">
      <div className="tab-row" role="tablist">
        {items.map((item, n) => (
          <button key={item.key} type="button" role="tab" aria-selected={n === i}
            className={`tab ${n === i ? 'on' : ''} ${item.bad ? 'bad' : ''}`} onClick={() => setCurrent(n)}>
            <ModelDot model={item.model} />
            {shortName(item.model)}
            {item.badge && <span className="tab-badge">{item.badge}</span>}
          </button>
        ))}
      </div>
      <div className="tab-panel" role="tabpanel">{render(items[i])}</div>
    </div>
  );
}

function Plan({ plan }) {
  if (!plan.length) return null;
  return (
    <ol className="plan" aria-label="What the orchestrator decided">
      {plan.map((p) => (
        <li key={p.round} className={`plan-step ${p.action}`}>
          <span className="plan-round">Round {p.round}</span>
          <div className="plan-body">
            <p className="plan-head">
              {p.action === 'answer'
                ? <><b>Answer now</b>{p.round === 1 ? ' · nobody consulted' : ''}</>
                : <><b>Consult {p.tasks.length}</b>{p.review ? ' · with peer review' : ''}</>}
              {p.fallback && <span className="pill warn">fallback</span>}
            </p>
            {p.reason && <p className="plan-reason">{p.reason}</p>}
            {p.action === 'consult' && (
              <ul className="plan-tasks">
                {p.tasks.map((t) => (
                  <li key={t.member}><ModelName model={t.member} />{t.task ? <span className="task">{t.task}</span> : <span className="muted small">the question as asked</span>}</li>
                ))}
              </ul>
            )}
          </div>
        </li>
      ))}
    </ol>
  );
}

function Standings({ standings, counted, total }) {
  if (!standings.length) return null;
  return (
    <div className="standings" aria-label="Standings from the peer review">
      {standings.map((s, i) => (
        <div key={s.model} className="standing">
          <span className="place">{i + 1}</span>
          <ModelName model={s.model} />
          <span className="bar"><span style={{ width: `${Math.max(4, s.score * 100)}%` }} /></span>
          <span className="score" title={`Average place ${s.average_place} from ${s.votes} review(s)`}>{Math.round(s.score * 100)}</span>
        </div>
      ))}
      <p className="muted small">Score: 100 means every reviewer ranked it first. Reviewers never see their own answer.{total > 0 && ` ${counted} of ${total} reviews counted.`}</p>
    </div>
  );
}

function waiting(turn) {
  const okCount = turn.answers.filter((a) => a.ok && (a.round || 1) === turn.round).length;
  switch (turn.stage) {
    case 'plan': return turn.round > 1 ? 'The orchestrator is reading the results and deciding what next…' : 'The orchestrator is deciding how to answer…';
    case 'answers': return `Consulting: ${turn.answers.filter((a) => (a.round || 1) === turn.round).length} of ${turn.members.length || '…'} answered`;
    case 'reviews': return `Peer review: ${turn.reviews.filter((r) => (r.round || 1) === turn.round).length} of ${okCount} done`;
    case 'verdict': return turn.mode === 'orchestrated' ? 'The orchestrator is writing the answer…' : 'The chairman is writing the answer…';
    default: return 'Starting…';
  }
}

function Listen({ id, text, voice }) {
  const [speaking, setSpeaking] = useState(null);
  const [error, setError] = useState('');
  useEffect(() => onSpeaking(setSpeaking), []);
  if (!voice || !voice.ready) return null;
  const on = speaking === id;
  return (
    <>
      <button type="button" className={`listen${on ? ' on' : ''}`} onClick={() => { setError(''); if (on) stop(); else speak(id, text, setError); }}
        aria-pressed={on} aria-label={on ? 'Stop reading aloud' : 'Read the answer aloud'}>
        <Icon name={on ? 'stop' : 'speaker'} size={14} />{on ? 'Stop' : 'Listen'}
        {on && <span className="eq" aria-hidden="true"><i /><i /><i /><i /></span>}
      </button>
      {error && <span className="listen-error">{error}</span>}
    </>
  );
}

function Verdict({ turn, voice }) {
  const v = turn.verdict;
  if (!v) return null;
  return (
    <div className={`verdict resolve ${v.fallback ? 'fallback' : ''}`}>
      <div className="verdict-head">
        <span className="eyebrow">{v.fallback ? 'Top-ranked answer' : turn.mode === 'orchestrated' ? 'The answer' : "The team's answer"}</span>
        <span className="by"><Listen id={turn.id} text={v.content} voice={voice} />by <ModelName model={v.served_by || v.model} strong />{v.served_by ? ' (fallback)' : ''}</span>
      </div>
      {v.fallback && <p className="notice"><Icon name="alert" size={14} /> The {turn.mode === 'orchestrated' ? 'orchestrator' : 'chairman'} couldn't write it ({v.error}). This is the best-ranked answer.</p>}
      <Markdown>{v.content}</Markdown>
      <Reasoning text={v.reasoning} />
    </div>
  );
}

export default function Turn({ turn, team = [], voice = null }) {
  const [open, setOpen] = useState(false);
  const okAnswers = turn.answers.filter((a) => a.ok);
  const failed = turn.status === 'failed' && !turn.verdict;
  const unreadable = turn.reviews.filter((r) => r.ok && !r.readable).length;
  const rounds = new Set(turn.answers.map((a) => a.round || 1)).size;
  const tag = (item) => (rounds > 1 ? `r${item.round || 1}` : '');
  const consulted = turn.mode === 'orchestrated' && turn.plan.length > 0 && turn.answers.length === 0 && turn.status !== 'running';
  const cost = turn.usage && (turn.usage.unpriced ? `≥ ${money(turn.usage.cost)}` : money(turn.usage.cost));

  return (
    <article className="turn">
      <div className="question">
        <Markdown>{turn.question}</Markdown>
        {turn.attachments.length > 0 && (
          <ul className="q-attachments">
            {turn.attachments.map((a) => (
              <li key={a.name}><Icon name="doc" size={13} />{a.name}<span>{a.kind === 'pdf' ? 'PDF' : a.kind === 'word' ? 'Word' : 'text'} · {size(a.bytes)}{a.truncated ? ' · first part' : ''}</span></li>
            ))}
          </ul>
        )}
      </div>
      <section className={`council-card spot${turn.status === 'running' ? ' live' : ''}`}>
        <div className="card-head">
          <Orbit turn={turn} team={team} size={200} />
          <div className="card-side">
            <Tracker turn={turn} />
            {turn.mode === 'orchestrated' && <Plan plan={turn.plan} />}
            {turn.status === 'running' && !turn.verdict && <div className="verdict waiting"><Spinner /><span>{waiting(turn)}</span></div>}
          </div>
        </div>
        {failed ? (
          <div className="verdict failed"><Icon name="alert" /> {turn.error || 'No answer could be written.'}</div>
        ) : turn.status === 'interrupted' && !turn.verdict ? (
          <div className="verdict failed"><Icon name="alert" /> This turn was cut off when Quorum restarted. Ask again to get an answer.</div>
        ) : (
          <Verdict turn={turn} voice={voice} />
        )}

        <Standings standings={turn.standings} counted={turn.reviews.filter((r) => r.ok && r.readable).length} total={turn.reviews.length} />

        {(turn.answers.length > 0 || (turn.status === 'running' && turn.stage === 'answers')) && !consulted && (
          <button type="button" className="disclose" onClick={() => setOpen(!open)} aria-expanded={open}>
            <span className={`chev ${open ? 'open' : ''}`}><Icon name="chevron" size={14} /></span>
            {turn.mode === 'orchestrated' ? 'What the team said' : 'How the team got here'}
            <span className="muted small">
              {okAnswers.length} answer{okAnswers.length === 1 ? '' : 's'} · {turn.reviews.length} review{turn.reviews.length === 1 ? '' : 's'}
              {rounds > 1 ? ` · ${rounds} rounds` : ''}{unreadable ? ` · ${unreadable} unreadable` : ''}
            </span>
          </button>
        )}

        {open && (
          <div className="deliberation">
            <h4>Answers</h4>
            <Tabs
              empty="No answers yet."
              items={[
                ...turn.answers.map((a) => ({ key: a.id || a.model, model: a.model, bad: !a.ok,
                  badge: [tag(a), a.ok ? (a.seconds ? `${a.seconds}s` : '') : 'failed'].filter(Boolean).join(' · '), a })),
                ...(turn.status === 'running' && turn.stage === 'answers'
                  ? turn.members.filter((m) => !turn.answers.some((a) => a.model === m && (a.round || 1) === turn.round)).map((m) => ({ key: `wait:${m}`, model: m, badge: '…', a: null }))
                  : []),
              ]}
              render={({ a, model }) => !a ? <p className="muted"><Spinner /> {shortName(model)} is answering…</p>
                : !a.ok ? <p className="notice bad"><Icon name="alert" size={14} /> {a.error}</p>
                : (<>
                    {a.task && <p className="asked"><span className="muted small">Asked to:</span> {a.task}</p>}
                    <Markdown>{a.content}</Markdown>
                    {a.served_by && <p className="muted small">Answered by {a.served_by} after a fallback.</p>}
                    <Reasoning text={a.reasoning} />
                  </>)}
            />
            {turn.reviews.length > 0 && <h4>Peer reviews</h4>}
            {turn.reviews.length > 0 && (
              <Tabs
                empty=""
                items={turn.reviews.map((r) => ({ key: r.id || r.reviewer, model: r.reviewer, bad: !r.ok || !r.readable,
                  badge: [tag(r), !r.ok ? 'failed' : !r.readable ? 'unreadable' : ''].filter(Boolean).join(' · '), r }))}
                render={({ r }) => !r.ok ? <p className="notice bad"><Icon name="alert" size={14} /> {r.error}</p> : (
                  <>
                    <div className="key">
                      <span className="muted small">This reviewer saw:</span>
                      {Object.entries(r.labels).map(([label, model]) => <span key={label} className="key-chip"><b>{label}</b> = <ModelName model={model} /></span>)}
                    </div>
                    <Markdown>{r.critique}</Markdown>
                    {r.ranking_models ? (
                      <p className="ranked"><span className="muted small">Read as:</span>{' '}
                        {r.ranking_models.map((m, i) => <span key={m} className="rank-chip">{i + 1}. {shortName(m)}</span>)}</p>
                    ) : r.readable ? null : (
                      <p className="notice"><Icon name="alert" size={14} /> This ranking didn't name every answer exactly once, so it isn't counted.</p>
                    )}
                  </>
                )}
              />
            )}
          </div>
        )}

        {turn.usage && (
          <footer className="usage">
            <span>{turn.usage.calls || 0} calls</span>
            <span>{Math.round((turn.usage.prompt_tokens || 0) + (turn.usage.completion_tokens || 0)).toLocaleString()} tokens</span>
            <span title={turn.usage.unpriced ? `${turn.usage.unpriced} call(s) to models without a known price aren't included` : undefined}>{cost}</span>
            {turn.seconds?.total != null && <span>{turn.seconds.total}s</span>}
          </footer>
        )}
      </section>
    </article>
  );
}
