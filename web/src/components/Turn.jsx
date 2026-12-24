import { useState } from 'react';
import { Icon, Markdown, ModelDot, ModelName, Spinner } from './Bits.jsx';
import { money, shortName } from '../turnState.js';

const STAGES = [
  ['answers', 'Answers'],
  ['reviews', 'Peer review'],
  ['verdict', 'Verdict'],
];

function Tracker({ turn }) {
  const at = turn.stage;
  const order = STAGES.map(([k]) => k);
  const reached = (k) => {
    if (turn.status !== 'running') return true;
    return order.indexOf(k) <= order.indexOf(at);
  };
  return (
    <ol className="tracker" aria-label="Progress">
      {STAGES.map(([key, label]) => {
        const live = turn.status === 'running' && at === key;
        const done = reached(key) && !live;
        return (
          <li key={key} className={`${live ? 'live' : ''} ${done ? 'done' : ''}`}>
            <span className="tick">{live ? <Spinner /> : done ? <Icon name="check" size={12} /> : null}</span>
            {label}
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

function Standings({ standings, counted, total }) {
  if (!standings.length) return null;
  return (
    <div className="standings" aria-label="Standings from the peer review">
      {standings.map((s, i) => (
        <div key={s.model} className="standing">
          <span className="place">{i + 1}</span>
          <ModelName model={s.model} />
          <span className="bar"><span style={{ width: `${Math.max(4, s.score * 100)}%` }} /></span>
          <span className="score" title={`Average place ${s.average_place} from ${s.votes} review(s)`}>
            {Math.round(s.score * 100)}
          </span>
        </div>
      ))}
      <p className="muted small">
        Score: 100 means every reviewer ranked it first. Reviewers never see their own answer.
        {total > 0 && ` ${counted} of ${total} reviews counted.`}
      </p>
    </div>
  );
}

function Verdict({ turn }) {
  const v = turn.verdict;
  if (!v) {
    return (
      <div className="verdict waiting">
        <Spinner />
        <span>
          {turn.stage === 'answers' && `Waiting for answers: ${turn.answers.length} of ${turn.members.length || '…'} in`}
          {turn.stage === 'reviews' && `The members are reviewing each other: ${turn.reviews.length} of ${turn.answers.filter((a) => a.ok).length} done`}
          {turn.stage === 'verdict' && 'The chairman is writing the answer…'}
          {!turn.stage && 'Working…'}
        </span>
      </div>
    );
  }
  return (
    <div className={`verdict ${v.fallback ? 'fallback' : ''}`}>
      <div className="verdict-head">
        <span className="eyebrow">{v.fallback ? 'Top-ranked answer' : "The council's answer"}</span>
        <span className="by">by <ModelName model={v.model} strong /></span>
      </div>
      {v.fallback && (
        <p className="notice"><Icon name="alert" size={14} /> The chairman couldn't answer ({v.error}). This is the answer the reviews ranked highest.</p>
      )}
      <Markdown>{v.content}</Markdown>
      <Reasoning text={v.reasoning} />
    </div>
  );
}

export default function Turn({ turn }) {
  const okAnswers = turn.answers.filter((a) => a.ok);
  const [open, setOpen] = useState(false);
  const failed = turn.status === 'failed' && !turn.verdict;
  const unreadable = turn.reviews.filter((r) => r.ok && !r.readable).length;
  return (
    <article className="turn">
      <div className="question"><Markdown>{turn.question}</Markdown></div>

      <section className="council-card">
        <Tracker turn={turn} />
        {failed ? (
          <div className="verdict failed"><Icon name="alert" /> {turn.error || 'The council could not answer.'}</div>
        ) : turn.status === 'interrupted' && !turn.verdict ? (
          <div className="verdict failed"><Icon name="alert" /> This turn was cut off when Quorum restarted. Ask again to get an answer.</div>
        ) : (
          <Verdict turn={turn} />
        )}

        <Standings standings={turn.standings} counted={turn.reviews.filter((r) => r.ok && r.readable).length} total={turn.reviews.length} />

        {(turn.answers.length > 0 || turn.status === 'running') && (
          <button type="button" className="disclose" onClick={() => setOpen(!open)} aria-expanded={open}>
            <span className={`chev ${open ? 'open' : ''}`}><Icon name="chevron" size={14} /></span>
            How the council got here
            <span className="muted small">
              {okAnswers.length} answers · {turn.reviews.length} reviews{unreadable ? ` · ${unreadable} unreadable ranking${unreadable > 1 ? 's' : ''}` : ''}
            </span>
          </button>
        )}

        {open && (
          <div className="deliberation">
            <h4>Answers</h4>
            <Tabs
              empty="No answers yet."
              items={[
                ...turn.answers.map((a) => ({ key: a.model, model: a.model, bad: !a.ok, badge: a.ok ? (a.seconds ? `${a.seconds}s` : '') : 'failed', a })),
                ...turn.members.filter((m) => !turn.answers.some((a) => a.model === m)).map((m) => ({ key: m, model: m, badge: '…', a: null })),
              ]}
              render={({ a, model }) => !a ? <p className="muted"><Spinner /> {shortName(model)} is answering…</p>
                : !a.ok ? <p className="notice bad"><Icon name="alert" size={14} /> {a.error}</p>
                : (<><Markdown>{a.content}</Markdown><Reasoning text={a.reasoning} /></>)}
            />

            {turn.reviews.length > 0 && <h4>Peer reviews</h4>}
            {turn.reviews.length > 0 && (
              <Tabs
                empty=""
                items={turn.reviews.map((r) => ({ key: r.reviewer, model: r.reviewer, bad: !r.ok || !r.readable, badge: !r.ok ? 'failed' : !r.readable ? 'unreadable' : '', r }))}
                render={({ r }) => !r.ok ? <p className="notice bad"><Icon name="alert" size={14} /> {r.error}</p> : (
                  <>
                    <div className="key">
                      <span className="muted small">This reviewer saw:</span>
                      {Object.entries(r.labels).map(([label, model]) => (
                        <span key={label} className="key-chip"><b>{label}</b> = <ModelName model={model} /></span>
                      ))}
                    </div>
                    <Markdown>{r.critique}</Markdown>
                    {r.ranking_models ? (
                      <p className="ranked">
                        <span className="muted small">Read as:</span>{' '}
                        {r.ranking_models.map((m, i) => <span key={m} className="rank-chip">{i + 1}. {shortName(m)}</span>)}
                      </p>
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
            <span>{money(turn.usage.cost)}</span>
            {turn.seconds?.total != null && <span>{turn.seconds.total}s</span>}
          </footer>
        )}
      </section>
    </article>
  );
}
