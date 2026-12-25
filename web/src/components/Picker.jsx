import { useEffect, useId, useMemo, useRef, useState } from 'react';
import { Icon, ModelDot } from './Bits.jsx';
import { provider, shortName } from '../turnState.js';

const GROUPS = { anthropic: 'Anthropic', openai: 'OpenAI', google: 'Google', ollama: 'On this computer (Ollama)' };

// A model picker that looks like the rest of the app: a field with the chosen model, and a floating panel
// with search, models grouped by provider, keyboard control, and the option to use any id you type.
export default function Picker({ value, onChange, models, placeholder = 'Choose a model', exclude = [], allowEmpty = false, emptyLabel = 'None' }) {
  const [open, setOpen] = useState(false);
  const [q, setQ] = useState('');
  const [active, setActive] = useState(0);
  const box = useRef(null);
  const search = useRef(null);
  const id = useId();

  const options = useMemo(() => {
    const needle = q.trim().toLowerCase();
    const list = [...new Set(models)].filter((m) => !exclude.includes(m) && (!needle || m.toLowerCase().includes(needle)));
    const typed = q.trim();
    const custom = typed && /^[a-z0-9][a-z0-9_.-]*\/[A-Za-z0-9_.:-]+$/.test(typed) && !list.includes(typed) ? [typed] : [];
    return [...(allowEmpty && !needle ? [''] : []), ...custom, ...list];
  }, [models, q, exclude, allowEmpty]);

  const grouped = useMemo(() => {
    const out = [];
    for (const m of options) {
      const g = m === '' ? '' : !models.includes(m) ? 'Use this id' : GROUPS[provider(m)] || `${provider(m)}/`;
      if (!out.length || out[out.length - 1].label !== g) out.push({ label: g, items: [] });
      out[out.length - 1].items.push(m);
    }
    return out;
  }, [options, models]);

  useEffect(() => {
    if (!open) return undefined;
    setActive(0);
    requestAnimationFrame(() => search.current?.focus());
    const away = (e) => { if (box.current && !box.current.contains(e.target)) setOpen(false); };
    document.addEventListener('pointerdown', away);
    return () => document.removeEventListener('pointerdown', away);
  }, [open]);

  const choose = (m) => { onChange(m); setOpen(false); setQ(''); };
  const key = (e) => {
    if (e.key === 'ArrowDown') { e.preventDefault(); setActive((a) => Math.min(a + 1, options.length - 1)); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); setActive((a) => Math.max(a - 1, 0)); }
    else if (e.key === 'Enter') { e.preventDefault(); if (options[active] !== undefined) choose(options[active]); }
    else if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); setOpen(false); }
  };

  let n = -1;
  return (
    <div className={`picker${open ? ' open' : ''}`} ref={box}>
      <button type="button" className="picker-field" onClick={() => setOpen(!open)} aria-haspopup="listbox" aria-expanded={open} aria-controls={id}>
        {value ? (
          <span className="picker-value"><ModelDot model={value} /><b>{shortName(value)}</b><span className="picker-provider">{provider(value)}</span></span>
        ) : <span className="picker-placeholder">{allowEmpty ? emptyLabel : placeholder}</span>}
        <span className="picker-chev"><Icon name="chevron" size={14} /></span>
      </button>
      {open && (
        <div className="picker-panel" role="dialog" aria-label={placeholder}>
          <label className="picker-search">
            <Icon name="search" size={14} />
            <input ref={search} value={q} onChange={(e) => { setQ(e.target.value); setActive(0); }} onKeyDown={key}
              placeholder="Search, or type provider/model" aria-label="Search models" aria-controls={id} />
          </label>
          <div className="picker-list" role="listbox" id={id}>
            {options.length === 0 && <p className="picker-empty">No models match. Type a full id like <code>ollama/llama3.3</code>.</p>}
            {grouped.map((g) => (
              <div key={g.label || 'none'}>
                {g.label && <p className="picker-group">{g.label}</p>}
                {g.items.map((m) => {
                  n += 1;
                  const i = n;
                  return (
                    <button key={m || 'none'} type="button" role="option" aria-selected={m === value}
                      className={`picker-option${i === active ? ' active' : ''}${m === value ? ' chosen' : ''}`}
                      onMouseEnter={() => setActive(i)} onClick={() => choose(m)}>
                      {m === '' ? <span className="picker-none">{emptyLabel}</span> : (
                        <><ModelDot model={m} /><span className="picker-name">{shortName(m)}</span><span className="picker-id">{m}</span></>
                      )}
                      {m === value && <Icon name="check" size={14} />}
                    </button>
                  );
                })}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
