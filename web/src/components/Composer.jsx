import { useEffect, useRef, useState } from 'react';
import { Icon } from './Bits.jsx';

export default function Composer({ onAsk, busy, disabled, placeholder }) {
  const [text, setText] = useState('');
  const ref = useRef(null);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    el.style.height = 'auto';
    el.style.height = `${Math.min(el.scrollHeight, 240)}px`;
    el.style.overflowY = el.scrollHeight > 240 ? 'auto' : 'hidden';   // no scrollbar until it's needed
  }, [text]);

  const send = () => {
    const q = text.trim();
    if (!q || busy || disabled) return;
    onAsk(q);
    setText('');
  };

  return (
    <div className="composer">
      <textarea
        ref={ref}
        rows={1}
        value={text}
        placeholder={placeholder}
        disabled={disabled}
        onChange={(e) => setText(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
            e.preventDefault();
            send();
          }
        }}
        aria-label="Your question"
      />
      <button type="button" className="send" onClick={send} disabled={!text.trim() || busy || disabled} aria-label="Ask the council">
        <Icon name="send" size={18} />
      </button>
      <p className="hint">{busy ? 'The council is deliberating…' : 'Enter to ask · Shift+Enter for a new line'}</p>
    </div>
  );
}
