import { forwardRef, useEffect, useImperativeHandle, useRef, useState } from 'react';
import { api } from '../api.js';
import { Icon } from './Bits.jsx';

const SR = typeof window !== 'undefined' ? window.SpeechRecognition || window.webkitSpeechRecognition : null;

function readFile(file) {
  return new Promise((resolve, reject) => {
    const r = new FileReader();
    r.onload = () => resolve(String(r.result).split(',')[1] || '');
    r.onerror = () => reject(new Error(`Couldn't read ${file.name}`));
    r.readAsDataURL(file);
  });
}

export function kindOf(name) {
  const ext = name.split('.').pop().toLowerCase();
  return ext === 'pdf' ? 'pdf' : ext === 'docx' ? 'word' : 'text';
}

export function size(bytes) {
  return bytes < 1024 ? `${bytes} B` : bytes < 1024 * 1024 ? `${Math.round(bytes / 1024)} KB` : `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

// The command bar: type, dictate or drop documents; the ring wakes as you type and races while the team works.
const Composer = forwardRef(function Composer({ onAsk, busy, disabled, placeholder, accept = [], maxFiles = 5, maxMb = 10 }, outer) {
  const [text, setText] = useState('');
  const [focus, setFocus] = useState(false);
  const [files, setFiles] = useState([]);
  const [drag, setDrag] = useState(false);
  const [listening, setListening] = useState(false);
  const [transcribing, setTranscribing] = useState(false);
  const [error, setError] = useState('');
  const ref = useRef(null);
  const picker = useRef(null);
  const speech = useRef(null);
  useImperativeHandle(outer, () => ({ focus: () => ref.current?.focus() }));

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    el.style.height = 'auto';
    el.style.height = `${Math.min(el.scrollHeight, 240)}px`;
    el.style.overflowY = el.scrollHeight > 240 ? 'auto' : 'hidden';
  }, [text]);

  useEffect(() => {
    const slash = (e) => {
      const t = e.target.tagName;
      if (e.key === '/' && t !== 'INPUT' && t !== 'TEXTAREA' && !e.metaKey && !e.ctrlKey) { e.preventDefault(); ref.current?.focus(); }
    };
    window.addEventListener('keydown', slash);
    return () => { window.removeEventListener('keydown', slash); speech.current?.stop?.(); };
  }, []);

  const add = async (list) => {
    setError('');
    const incoming = [...list];
    const room = maxFiles - files.length;
    if (incoming.length > room) setError(`Up to ${maxFiles} documents at a time.`);
    const next = [];
    for (const f of incoming.slice(0, Math.max(0, room))) {
      const ext = `.${f.name.split('.').pop().toLowerCase()}`;
      if (accept.length && !accept.includes(ext)) { setError(`${f.name}: Quorum reads PDF, Word, text, Markdown, CSV, JSON and code.`); continue; }
      if (f.size > maxMb * 1024 * 1024) { setError(`${f.name} is larger than ${maxMb} MB.`); continue; }
      try { next.push({ name: f.name, size: f.size, data: await readFile(f) }); } catch (e) { setError(e.message); }
    }
    setFiles((cur) => [...cur, ...next]);
  };

  // ---- voice: dictate live where the browser can, else record and transcribe ----
  const listen = async () => {
    setError('');
    if (listening) { speech.current?.stop(); return; }
    if (SR) {
      const rec = new SR();
      rec.lang = navigator.language || 'en-US';
      rec.continuous = true;
      rec.interimResults = true;
      const base = text ? `${text.trimEnd()} ` : '';
      rec.onresult = (e) => {
        let said = '';
        for (let i = 0; i < e.results.length; i += 1) said += e.results[i][0].transcript;
        setText(base + said);
      };
      rec.onerror = (e) => { if (e.error !== 'aborted' && e.error !== 'no-speech') setError(e.error === 'not-allowed' ? 'Allow the microphone to talk to Quorum.' : `Dictation stopped (${e.error}).`); };
      rec.onend = () => { setListening(false); ref.current?.focus(); };
      speech.current = rec;
      rec.start();
      setListening(true);
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const rec = new MediaRecorder(stream);
      const chunks = [];
      rec.ondataavailable = (e) => e.data.size && chunks.push(e.data);
      rec.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop());
        setListening(false);
        setTranscribing(true);
        try {
          const blob = new Blob(chunks, { type: rec.mimeType || 'audio/webm' });
          const audio = await readFile(new File([blob], 'voice'));
          const { text: said } = await api.transcribe(audio, blob.type);
          setText((t) => (t ? `${t.trimEnd()} ${said}` : said));
        } catch (e) {
          setError(e.message);
        } finally {
          setTranscribing(false);
          ref.current?.focus();
        }
      };
      speech.current = rec;
      rec.start();
      setListening(true);
    } catch {
      setError('Allow the microphone to talk to Quorum.');
    }
  };

  const send = () => {
    const q = text.trim();
    if ((!q && !files.length) || busy || disabled) return;
    if (listening) speech.current?.stop();
    onAsk(q, files);
    setText('');
    setFiles([]);
    setError('');
  };

  const ring = listening ? ' listening' : busy ? ' busy' : focus || text || files.length ? ' focus' : '';
  return (
    <div className="composer">
      <div className={`composer-box${ring}${drag ? ' dragging' : ''}`}
        onDragOver={(e) => { if ([...e.dataTransfer.types].includes('Files')) { e.preventDefault(); setDrag(true); } }}
        onDragLeave={(e) => { if (!e.currentTarget.contains(e.relatedTarget)) setDrag(false); }}
        onDrop={(e) => { e.preventDefault(); setDrag(false); add(e.dataTransfer.files); }}>
        <div className="composer-inner">
          {files.length > 0 && (
            <ul className="attachments" aria-label="Attached documents">
              {files.map((f, i) => (
                <li key={`${f.name}-${i}`} className={`attachment ${kindOf(f.name)}`}>
                  <span className="att-icon"><Icon name="doc" size={14} /></span>
                  <span className="att-name">{f.name}</span>
                  <span className="att-size">{size(f.size)}</span>
                  <button type="button" className="att-x" aria-label={`Remove ${f.name}`} onClick={() => setFiles(files.filter((_, j) => j !== i))}><Icon name="x" size={12} /></button>
                </li>
              ))}
            </ul>
          )}
          <textarea
            ref={ref}
            rows={1}
            value={text}
            placeholder={listening ? 'Listening… speak your question' : placeholder}
            disabled={disabled}
            onFocus={() => setFocus(true)}
            onBlur={() => setFocus(false)}
            onChange={(e) => setText(e.target.value)}
            onPaste={(e) => { if (e.clipboardData.files.length) { e.preventDefault(); add(e.clipboardData.files); } }}
            onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); send(); } }}
            aria-label="Your question"
          />
          <div className="composer-tools">
            <input ref={picker} type="file" multiple hidden accept={accept.join(',')} onChange={(e) => { add(e.target.files); e.target.value = ''; }} />
            <button type="button" className="tool" onClick={() => picker.current?.click()} disabled={disabled || files.length >= maxFiles}
              aria-label="Attach documents" title="Attach documents (PDF, Word, text, code…)"><Icon name="clip" size={18} /></button>
            <button type="button" className={`tool mic${listening ? ' on' : ''}`} onClick={listen} disabled={disabled || transcribing}
              aria-label={listening ? 'Stop listening' : 'Speak your question'} aria-pressed={listening}
              title={SR ? 'Speak: your browser types as you talk' : 'Record a voice message'}>
              {transcribing ? <span className="spinner" /> : <Icon name="mic" size={18} />}
              {listening && <span className="wave" aria-hidden="true"><i /><i /><i /><i /></span>}
            </button>
            <button type="button" className="send" onClick={send} disabled={(!text.trim() && !files.length) || busy || disabled} aria-label="Ask">
              <Icon name="send" size={18} />
            </button>
          </div>
        </div>
        {drag && <div className="drop-hint"><Icon name="clip" size={18} /> Drop to attach</div>}
      </div>
      {error && <p className="composer-error"><Icon name="alert" size={13} /> {error}</p>}
      <p className="hint">
        {busy ? <span>Your team is working on it…</span> : listening ? <span>Listening. Press the microphone again to stop.</span> : transcribing ? <span>Turning your voice into text…</span> : (
          <><span><kbd>Enter</kbd> to ask</span><span><kbd>Shift</kbd>+<kbd>Enter</kbd> new line</span><span><kbd>/</kbd> to type</span><span>Drop documents to attach</span></>
        )}
      </p>
    </div>
  );
});

export default Composer;
