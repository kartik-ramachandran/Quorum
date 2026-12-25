import { forwardRef, useEffect, useImperativeHandle, useRef, useState } from 'react';
import { Icon } from './Bits.jsx';

// The command bar: a gradient ring that wakes when you type and races while the team works.
const Composer = forwardRef(function Composer({ onAsk, busy, disabled, placeholder }, outer) {
  const [text, setText] = useState('');
  const [focus, setFocus] = useState(false);
  const ref = useRef(null);
  useImperativeHandle(outer, () => ({ focus: () => ref.current?.focus() }));

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    el.style.height = 'auto';
    el.style.height = `${Math.min(el.scrollHeight, 240)}px`;
    el.style.overflowY = el.scrollHeight > 240 ? 'auto' : 'hidden';   // no scrollbar until it's needed
  }, [text]);

  useEffect(() => {
    // "/" anywhere puts you in the bar, like a command palette.
    const slash = (e) => {
      const t = e.target.tagName;
      if (e.key === '/' && t !== 'INPUT' && t !== 'TEXTAREA' && !e.metaKey && !e.ctrlKey) { e.preventDefault(); ref.current?.focus(); }
    };
    window.addEventListener('keydown', slash);
    return () => window.removeEventListener('keydown', slash);
  }, []);

  const send = () => {
    const q = text.trim();
    if (!q || busy || disabled) return;
    onAsk(q);
    setText('');
  };

  return (
    <div className="composer">
      <div className={`composer-box${busy ? ' busy' : focus || text ? ' focus' : ''}`}>
        <textarea
          ref={ref}
          rows={1}
          value={text}
          placeholder={placeholder}
          disabled={disabled}
          onFocus={() => setFocus(true)}
          onBlur={() => setFocus(false)}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); send(); }
          }}
          aria-label="Your question"
        />
        <button type="button" className="send" onClick={send} disabled={!text.trim() || busy || disabled} aria-label="Ask">
          <Icon name="send" size={18} />
        </button>
      </div>
      <p className="hint">
        {busy ? <span>Your team is working on it…</span> : (
          <><span><kbd>Enter</kbd> to ask</span><span><kbd>Shift</kbd>+<kbd>Enter</kbd> new line</span><span><kbd>/</kbd> to type</span></>
        )}
      </p>
    </div>
  );
});

export default Composer;
