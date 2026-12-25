import { useEffect, useState } from 'react';
import { api } from '../api.js';
import { Icon, ModelName } from './Bits.jsx';
import Picker from './Picker.jsx';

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
  const [voice, setVoice] = useState(null);
  const [theme, setTheme] = useState(() => (document.documentElement.classList.contains('dark') ? 'dark' : 'light'));
  const [endpoint, setEndpoint] = useState({ name: '', base_url: '', key_env: '' });
  const [error, setError] = useState('');
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    api.settings().then(setS).catch((e) => setError(e.message));
    api.models().then((r) => setModels(r.models || [])).catch(() => {});
    api.providers().then((r) => setProviders(r.providers || [])).catch(() => {});
    api.voice().then(setVoice).catch(() => {});
  }, []);

  useEffect(() => {
    // while the voice downloads, show its progress
    if (!voice || !voice.downloading) return undefined;
    const t = setTimeout(() => api.voice().then(setVoice).catch(() => {}), 700);
    return () => clearTimeout(t);
  }, [voice]);

  useEffect(() => {
    const esc = (e) => e.key === 'Escape' && onClose();
    window.addEventListener('keydown', esc);
    return () => window.removeEventListener('keydown', esc);
  }, [onClose]);

  if (!s) return null;
  const set = (patch) => setS({ ...s, ...patch });
  const orchestrated = s.mode === 'orchestrated';
  const add = (m) => { if (m && !s.council.includes(m)) set({ council: [...s.council, m] }); };
  const known = [...new Set([...models, ...s.council, s.chairman])];
  const pickTheme = (t) => {
    setTheme(t);
    document.documentElement.classList.toggle('dark', t === 'dark');
    try { localStorage.setItem('quorum-theme', t); } catch { /* fine: it just won't be remembered */ }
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
        <Picker value={s.chairman} onChange={(m) => set({ chairman: m })} models={known} placeholder={orchestrated ? 'Choose the orchestrator' : 'Choose the chairman'} />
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
            <Picker value="" onChange={add} models={known} exclude={s.council} placeholder="Add a member…" />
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

        <h3 className="section-title">Voice</h3>
        {voice && (
          <div className="voice-card">
            {!voice.runtime ? (
              <p className="muted small">Quorum reads answers aloud with Kokoro, an open voice model that runs on this computer. Install it first: <code>pip install "quorum-council[voice]"</code>, then restart.</p>
            ) : !voice.downloaded ? (
              <>
                <p className="muted small">Answers can be read aloud by Kokoro, on this computer: nothing is sent anywhere. The voice is a one-time download of about {voice.size_mb} MB.</p>
                {voice.downloading ? (
                  <div className="progress" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round((voice.done / voice.total) * 100)}>
                    <span style={{ width: `${Math.max(3, (voice.done / voice.total) * 100)}%` }} />
                    <em>{Math.round((voice.done / voice.total) * 100)}%</em>
                  </div>
                ) : (
                  <button type="button" className="btn primary" onClick={() => api.downloadVoice().then(setVoice)}><Icon name="speaker" /> Download the voice</button>
                )}
                {voice.error && <p className="notice bad"><Icon name="alert" size={14} /> {voice.error}</p>}
              </>
            ) : (
              <>
                <p className="ready-line"><span className="state ready" /> Ready. Kokoro runs on this computer.</p>
                <label className="field-label">Voice</label>
                <div className="chips">
                  {Object.entries(voice.voices).map(([id, label]) => (
                    <button key={id} type="button" className={s.voice === id ? 'on' : ''} onClick={() => set({ voice: id })} style={{ textTransform: 'none' }}>{label}</button>
                  ))}
                </div>
                <label className="field-label">Speed</label>
                <div className="chips">
                  {[[0.85, 'Calm'], [1, 'Natural'], [1.15, 'Brisk'], [1.3, 'Fast']].map(([v, label]) => (
                    <button key={v} type="button" className={Math.abs(s.voice_speed - v) < 0.01 ? 'on' : ''} onClick={() => set({ voice_speed: v })}>{label}</button>
                  ))}
                </div>
                <label className="toggle">
                  <input type="checkbox" checked={s.speak_answers} onChange={(e) => set({ speak_answers: e.target.checked })} />
                  <span>Read new answers aloud</span>
                  <span className="muted small">Every answer gets a Listen button either way.</span>
                </label>
              </>
            )}
          </div>
        )}

        <h3 className="section-title">Appearance</h3>
        <div className="chips" role="radiogroup" aria-label="Appearance">
          {[['light', 'Light'], ['dark', 'Dark']].map(([v, label]) => (
            <button key={v} type="button" role="radio" aria-checked={theme === v} className={theme === v ? 'on' : ''} onClick={() => pickTheme(v)}>{label}</button>
          ))}
        </div>

        <h3 className="section-title">Advanced</h3>
        <label className="field-label">How hard Claude thinks</label>
        <div className="chips" role="radiogroup" aria-label="Claude effort">
          {['low', 'medium', 'high', 'xhigh', 'max'].map((x) => (
            <button key={x} type="button" role="radio" aria-checked={s.claude_effort === x} className={s.claude_effort === x ? 'on' : ''}
              onClick={() => set({ claude_effort: x })}>{x === 'xhigh' ? 'extra high' : x}</button>
          ))}
        </div>
        <p className="muted small">Higher thinks longer and costs more. High suits most questions.</p>
        <div className="two">
          <div>
            <label className="field-label" htmlFor="history">Earlier turns remembered</label>
            <input id="history" type="number" min="0" max="50" value={s.history_turns} onChange={(e) => set({ history_turns: Number(e.target.value) })} />
          </div>
          <div>
            <label className="field-label" htmlFor="timeout">Time limit per call (s)</label>
            <input id="timeout" type="number" min="10" max="900" value={s.timeout_s} onChange={(e) => set({ timeout_s: Number(e.target.value) })} />
          </div>
          <div>
            <label className="field-label">Title model</label>
            <Picker value={s.title_model || ''} onChange={(m) => set({ title_model: m || null })} models={known} allowEmpty emptyLabel="None (no extra call)" />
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
