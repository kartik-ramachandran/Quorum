import { useEffect, useState } from 'react';
import { api } from '../api.js';
import { Icon, ModelName } from './Bits.jsx';

const KEYED = { anthropic: 'sk-ant-…', openai: 'sk-…', google: 'AIza…' };

function Providers({ providers, onChange }) {
  const [draft, setDraft] = useState({});
  const [error, setError] = useState('');
  const save = async (id, value) => {
    setError('');
    try {
      const r = await api.saveKeys({ [id]: value });
      setDraft({ ...draft, [id]: '' });
      onChange(r.providers);
    } catch (e) {
      setError(e.message);
    }
  };
  return (
    <>
      <ul className="providers">
        {providers.map((p) => (
          <li key={p.id}>
            <span className={`state ${p.ready ? 'ready' : ''}`} aria-label={p.ready ? 'ready' : 'not ready'} />
            <span><b>{p.name}</b> <span className="muted small">· {p.note}</span></span>
            {p.id in KEYED && (
              <div className="key-row">
                <input type="password" autoComplete="off" placeholder={p.source === 'app' ? 'Replace the saved key' : `Paste a key (${KEYED[p.id]})`}
                  value={draft[p.id] || ''} onChange={(e) => setDraft({ ...draft, [p.id]: e.target.value })} aria-label={`${p.name} key`} />
                <button type="button" className="btn" disabled={!(draft[p.id] || '').trim()} onClick={() => save(p.id, draft[p.id])}>Save</button>
                {p.source === 'app' && <button type="button" className="btn ghost" onClick={() => save(p.id, '')}>Remove</button>}
              </div>
            )}
          </li>
        ))}
      </ul>
      <p className="muted small">Keys are kept on this computer, in Quorum's data folder, and never shown again. Keys in the environment (or a .env file) work too.</p>
      {error && <p className="notice bad"><Icon name="alert" size={14} /> {error}</p>}
    </>
  );
}

export default function Settings({ onClose, onSaved }) {
  const [s, setS] = useState(null);
  const [models, setModels] = useState([]);
  const [providers, setProviders] = useState([]);
  const [adding, setAdding] = useState('');
  const [endpoint, setEndpoint] = useState({ name: '', base_url: '', key_env: '' });
  const [error, setError] = useState('');
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    api.settings().then(setS).catch((e) => setError(e.message));
    api.models().then((r) => setModels(r.models || [])).catch(() => {});
    api.providers().then((r) => setProviders(r.providers || [])).catch(() => {});
  }, []);

  useEffect(() => {
    const esc = (e) => e.key === 'Escape' && onClose();
    window.addEventListener('keydown', esc);
    return () => window.removeEventListener('keydown', esc);
  }, [onClose]);

  if (!s) return null;
  const set = (patch) => setS({ ...s, ...patch });
  const orchestrated = s.mode === 'orchestrated';
  const add = () => {
    const m = adding.trim();
    if (m && !s.council.includes(m)) set({ council: [...s.council, m] });
    setAdding('');
  };
  const addEndpoint = () => {
    if (!endpoint.name.trim() || !endpoint.base_url.trim()) return;
    set({ endpoints: [...s.endpoints, { name: endpoint.name.trim().toLowerCase(), base_url: endpoint.base_url.trim(), key_env: endpoint.key_env.trim() || null }] });
    setEndpoint({ name: '', base_url: '', key_env: '' });
  };
  const save = async () => {
    setSaving(true);
    setError('');
    try {
      const saved = await api.saveSettings({ ...s, title_model: s.title_model || null });
      onSaved(saved);
      onClose();
    } catch (e) {
      setError(e.message);
    } finally {
      setSaving(false);
    }
  };
  const n = s.council.length;
  const calls = orchestrated
    ? `between 2 (it answers alone) and about ${s.max_rounds * (1 + n * 2) + 1}`
    : `${n * (s.review && n > 1 ? 2 : 1) + 1}`;

  return (
    <div className="scrim" onClick={onClose}>
      <div className="drawer" role="dialog" aria-modal="true" aria-label="Settings" onClick={(e) => e.stopPropagation()}>
        <header>
          <h2>Settings</h2>
          <button type="button" className="icon-btn" onClick={onClose} aria-label="Close"><Icon name="x" /></button>
        </header>
        <datalist id="model-list">{models.map((m) => <option key={m} value={m} />)}</datalist>

        <label className="field-label">How the team works</label>
        <div className="seg" role="radiogroup" aria-label="How the team works">
          <button type="button" role="radio" aria-checked={orchestrated} className={orchestrated ? 'on' : ''} onClick={() => set({ mode: 'orchestrated' })}>
            An orchestrator decides<small>One model chooses whom to ask, what to ask each, and when to answer.</small>
          </button>
          <button type="button" role="radio" aria-checked={!orchestrated} className={!orchestrated ? 'on' : ''} onClick={() => set({ mode: 'council' })}>
            Everyone answers<small>Every member answers and reviews the others; a chairman writes it up.</small>
          </button>
        </div>

        <label className="field-label" htmlFor="chairman">{orchestrated ? 'Orchestrator' : 'Chairman'}</label>
        <input id="chairman" list="model-list" value={s.chairman} onChange={(e) => set({ chairman: e.target.value })} />
        <p className="muted small">{orchestrated
          ? 'Plans each answer, reads what the members say, and writes the final answer. It can be a member too.'
          : 'Writes the final answer from everything the members said. It can be a member or not.'}</p>

        {orchestrated ? (
          <>
            <label className="field-label" htmlFor="rounds">Rounds at most</label>
            <input id="rounds" type="number" min="1" max="5" value={s.max_rounds} onChange={(e) => set({ max_rounds: Number(e.target.value) })} />
            <p className="muted small">Each round the orchestrator can consult members again, after reading what they said.</p>
          </>
        ) : (
          <label className="toggle">
            <input type="checkbox" checked={s.review} onChange={(e) => set({ review: e.target.checked })} />
            <span>Peer review</span>
            <span className="muted small">Members rank each other's answers anonymously before the chairman writes.</span>
          </label>
        )}

        <label className="field-label">{orchestrated ? 'The team it can use' : 'Members'} <span className="muted small">(up to 8)</span></label>
        <ul className="members">
          {s.council.map((m) => (
            <li key={m} className="with-note">
              <ModelName model={m} />
              <span className="muted small mono">{m}</span>
              <button type="button" className="icon-btn" aria-label={`Remove ${m}`} disabled={s.council.length <= 1}
                onClick={() => set({ council: s.council.filter((x) => x !== m) })}><Icon name="x" size={14} /></button>
              {orchestrated && (
                <div className="note">
                  <input value={s.notes[m] || ''} maxLength={200} placeholder="What it's good for (the orchestrator reads this)"
                    onChange={(e) => set({ notes: { ...s.notes, [m]: e.target.value } })} aria-label={`Note for ${m}`} />
                </div>
              )}
            </li>
          ))}
        </ul>
        {s.council.length < 8 && (
          <div className="add-row">
            <input list="model-list" value={adding} placeholder="provider/model, e.g. ollama/deepseek-r1:14b"
              onChange={(e) => setAdding(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && add()} />
            <button type="button" className="btn" onClick={add} disabled={!adding.trim()}>Add</button>
          </div>
        )}
        <p className="muted small">Model ids start with their provider: <code>anthropic/</code>, <code>openai/</code>, <code>google/</code>, <code>ollama/</code>, or an endpoint below.</p>

        <h3 className="section-title">Providers</h3>
        <Providers providers={providers} onChange={setProviders} />
        <label className="field-label" htmlFor="ollama">Ollama address</label>
        <input id="ollama" value={s.ollama_url} onChange={(e) => set({ ollama_url: e.target.value })} />

        <label className="field-label">OpenAI-compatible servers <span className="muted small">(LM Studio, vLLM, llama.cpp…)</span></label>
        {s.endpoints.length > 0 && (
          <ul className="members">
            {s.endpoints.map((e) => (
              <li key={e.name}>
                <b>{e.name}/</b>
                <span className="muted small mono">{e.base_url}{e.key_env ? ` · key from ${e.key_env}` : ''}</span>
                <button type="button" className="icon-btn" aria-label={`Remove ${e.name}`}
                  onClick={() => set({ endpoints: s.endpoints.filter((x) => x.name !== e.name) })}><Icon name="x" size={14} /></button>
              </li>
            ))}
          </ul>
        )}
        <div className="add-row">
          <input value={endpoint.name} placeholder="name, e.g. lab" onChange={(e) => setEndpoint({ ...endpoint, name: e.target.value })} aria-label="Endpoint name" />
          <input value={endpoint.base_url} placeholder="http://127.0.0.1:1234/v1" onChange={(e) => setEndpoint({ ...endpoint, base_url: e.target.value })} aria-label="Endpoint address" />
          <button type="button" className="btn" onClick={addEndpoint} disabled={!endpoint.name.trim() || !endpoint.base_url.trim()}>Add</button>
        </div>

        <h3 className="section-title">Advanced</h3>
        <div className="two">
          <div>
            <label className="field-label" htmlFor="effort">Claude effort</label>
            <select id="effort" value={s.claude_effort} onChange={(e) => set({ claude_effort: e.target.value })}>
              {['low', 'medium', 'high', 'xhigh', 'max'].map((x) => <option key={x} value={x}>{x}</option>)}
            </select>
          </div>
          <div>
            <label className="field-label" htmlFor="history">Earlier turns remembered</label>
            <input id="history" type="number" min="0" max="50" value={s.history_turns} onChange={(e) => set({ history_turns: Number(e.target.value) })} />
          </div>
          <div>
            <label className="field-label" htmlFor="timeout">Time limit per call (s)</label>
            <input id="timeout" type="number" min="10" max="900" value={s.timeout_s} onChange={(e) => set({ timeout_s: Number(e.target.value) })} />
          </div>
          <div>
            <label className="field-label" htmlFor="title-model">Title model</label>
            <input id="title-model" list="model-list" value={s.title_model || ''} placeholder="Empty: no extra call" onChange={(e) => set({ title_model: e.target.value })} />
          </div>
        </div>

        <p className="cost-note">Each question costs <b>{calls}</b> model calls with these settings.</p>
        {error && <p className="notice bad"><Icon name="alert" size={14} /> {error}</p>}
        <footer>
          <button type="button" className="btn ghost" onClick={onClose}>Cancel</button>
          <button type="button" className="btn primary" onClick={save} disabled={saving}>{saving ? 'Saving…' : 'Save'}</button>
        </footer>
      </div>
    </div>
  );
}
