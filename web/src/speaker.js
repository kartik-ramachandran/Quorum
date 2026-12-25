// Reads answers aloud through Kokoro on this computer. The answer is split into sentence-sized chunks so
// speech starts within a moment, and the next chunk is made while the current one plays.

const listeners = new Set();
let current = null;   // { id, stop }

function emit() { for (const fn of listeners) fn(current ? current.id : null); }

export function onSpeaking(fn) {
  listeners.add(fn);
  fn(current ? current.id : null);
  return () => listeners.delete(fn);
}

export function plain(markdown) {
  return String(markdown || '')
    .replace(/```[\s\S]*?```/g, ' There\'s a code example here, on screen. ')
    .replace(/`([^`]+)`/g, '$1')
    .replace(/!\[[^\]]*\]\([^)]*\)/g, '')
    .replace(/\[([^\]]+)\]\([^)]*\)/g, '$1')
    .replace(/^\s{0,3}#{1,6}\s*/gm, '')
    .replace(/^\s*(?:[-*+]|\d+[.)])\s+/gm, '')
    .replace(/(\*\*|__|\*|_|~~)(.+?)\1/g, '$2')
    .replace(/\|/g, ', ')
    .replace(/\n{2,}/g, '. ')
    .replace(/\s+/g, ' ')
    .replace(/([.!?])\s*\.(\s|$)/g, '$1$2')
    .trim();
}

function pack(pieces, size, joiner) {
  const out = [];
  let buf = '';
  for (const p of pieces) {
    if (buf && (buf + joiner + p).length > size) { out.push(buf); buf = p; } else buf = buf ? buf + joiner + p : p;
  }
  if (buf) out.push(buf);
  return out;
}

// One sentence that's too long: split at commas and semicolons, then between words.
function splitLong(sentence, size) {
  if (sentence.length <= size) return [sentence];
  const clauses = pack(sentence.split(/(?<=[,;:])\s+/), size, ' ');
  return clauses.flatMap((c) => (c.length <= size ? [c] : pack(c.split(/\s+/), size, ' ')));
}

export function chunks(text, size = 320) {
  const sentences = (text.match(/[^.!?]+[.!?]+["')\]]*\s*|[^.!?]+$/g) || [text]).map((x) => x.trim()).filter(Boolean);
  const out = pack(sentences.flatMap((x) => splitLong(x, size)), size, ' ');
  // a short first chunk, so speech starts within a moment
  if (out.length && out[0].length > 160) {
    const first = out[0];
    let cut = -1;
    for (const m of first.matchAll(/[,;:]\s/g)) { if (m.index >= 40 && m.index < 160) { cut = m.index; break; } }
    if (cut === -1) cut = first.lastIndexOf(' ', 150);
    if (cut > 20) out.splice(0, 1, first.slice(0, cut + 1).trim(), first.slice(cut + 1).trim());
  }
  return out;
}

async function fetchAudio(text, signal) {
  const res = await fetch('/api/speak', {
    method: 'POST', credentials: 'same-origin', signal,
    headers: { 'Content-Type': 'application/json', 'X-Quorum': '1' },
    body: JSON.stringify({ text }),
  });
  if (!res.ok) {
    let message = 'Quorum couldn\'t speak that.';
    try { message = (await res.json()).detail || message; } catch { /* keep the default */ }
    throw new Error(message);
  }
  return URL.createObjectURL(await res.blob());
}

export function stop() {
  if (current) current.stop();
}

export async function speak(id, markdown, onError) {
  stop();
  const parts = chunks(plain(markdown));
  if (!parts.length) return;
  const ctrl = new AbortController();
  let audio = null;
  let stopped = false;
  const urls = [];
  current = {
    id,
    stop: () => {
      stopped = true;
      ctrl.abort();
      if (audio) audio.pause();
      urls.forEach((u) => URL.revokeObjectURL(u));
      if (current && current.id === id) { current = null; emit(); }
    },
  };
  emit();
  try {
    let next = fetchAudio(parts[0], ctrl.signal);
    for (let i = 0; i < parts.length && !stopped; i += 1) {
      const url = await next;
      urls.push(url);
      if (i + 1 < parts.length) next = fetchAudio(parts[i + 1], ctrl.signal);
      audio = new Audio(url);
      await new Promise((resolve, reject) => {
        audio.onended = resolve;
        audio.onerror = () => reject(new Error('The audio couldn\'t play.'));
        audio.play().catch(reject);
      });
    }
  } catch (e) {
    if (!stopped && e.name !== 'AbortError' && onError) onError(e.message);
  } finally {
    if (current && current.id === id) current.stop();
  }
}
