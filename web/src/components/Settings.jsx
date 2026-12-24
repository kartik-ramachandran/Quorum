import { useEffect, useState } from 'react';
import { api } from '../api.js';
import { Icon, ModelName } from './Bits.jsx';

export default function Settings({ onClose, onSaved }) {
  const [s, setS] = useState(null);
  const [models, setModels] = useState([]);
  const [adding, setAdding] = useState('');
  const [error, setError] = useState('');
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    api.settings().then(setS).catch((e) => setError(e.message));
    api.models().then((r) => setModels(r.models || [])).catch(() => {});
  }, []);

  useEffect(() => {
    const esc = (e) => e.key === 'Escape' && onClose();
    window.addEventListener('keydown', esc);
    return () => window.removeEventListener('keydown', esc);
  }, [onClose]);

  if (!s) return null;
  const set = (patch) => setS({ ...s, ...patch });
  const add = () => {
    const m = adding.trim();
    if (m && !s.council.includes(m)) set({ council: [...s.council, m] });
    setAdding('');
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
  const calls = s.council.length * (s.review && s.council.length > 1 ? 2 : 1) + 1 + (s.title_model ? 1 : 0);

  return (
    <div className="scrim" onClick={onClose}>
      <div className="drawer" role="dialog" aria-modal="true" aria-label="Council settings" onClick={(e) => e.stopPropagation()}>
        <header>
          <h2>Council settings</h2>
          <button type="button" className="icon-btn" onClick={onClose} aria-label="Close"><Icon name="x" /></button>
        </header>
        <datalist id="model-list">{models.map((m) => <option key={m} value={m} />)}</datalist>

        <label className="field-label">Members <span className="muted small">(up to 8)</span></label>
        <ul className="members">
          {s.council.map((m) => (
            <li key={m}>
              <ModelName model={m} />
              <span className="muted small mono">{m}</span>
              <button type="button" className="icon-btn" aria-label={`Remove ${m}`} disabled={s.council.length <= 1}
                onClick={() => set({ council: s.council.filter((x) => x !== m) })}><Icon name="x" size={14} /></button>
            </li>
          ))}
        </ul>
        {s.council.length < 8 && (
          <div className="add-row">
            <input list="model-list" value={adding} placeholder="provider/model, e.g. moonshotai/kimi-k3"
              onChange={(e) => setAdding(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && add()} />
            <button type="button" className="btn" onClick={add} disabled={!adding.trim()}>Add</button>
          </div>
        )}

        <label className="field-label" htmlFor="chairman">Chairman</label>
        <input id="chairman" list="model-list" value={s.chairman} onChange={(e) => set({ chairman: e.target.value })} />
        <p className="muted small">Writes the final answer from everything the members said. It can be a member or not.</p>

        <label className="toggle">
          <input type="checkbox" checked={s.review} onChange={(e) => set({ review: e.target.checked })} />
          <span>Peer review</span>
          <span className="muted small">Members rank each other's answers anonymously before the chairman writes.</span>
        </label>

        <div className="two">
          <div>
            <label className="field-label" htmlFor="history">Earlier turns remembered</label>
            <input id="history" type="number" min="0" max="50" value={s.history_turns}
              onChange={(e) => set({ history_turns: Number(e.target.value) })} />
          </div>
          <div>
            <label className="field-label" htmlFor="timeout">Time limit per model (s)</label>
            <input id="timeout" type="number" min="10" max="900" value={s.timeout_s}
              onChange={(e) => set({ timeout_s: Number(e.target.value) })} />
          </div>
        </div>

        <label className="field-label" htmlFor="title-model">Title model <span className="muted small">(optional)</span></label>
        <input id="title-model" list="model-list" value={s.title_model || ''} placeholder="Leave empty: titles come from the question, at no cost"
          onChange={(e) => set({ title_model: e.target.value })} />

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
