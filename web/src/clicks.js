// Every button answers a click: a springy squeeze, a ripple of light from where you pressed,
// and on the main actions a small burst of sparks. One listener for the whole app, Web Animations
// only (no inline styles in markup, nothing that fights a button's own CSS animations).

const PRESSABLE = 'button, a.btn, [role="tab"], [role="radio"], [role="option"], .example';
const SPARKY = '.btn.primary, .send, .example';
const NO_RIPPLE = '.theme-switch button';
const SPARK_COLOURS = ['#8b5cf6', '#ec4899', '#6366f1', '#f59e0b', '#22d3ee'];

// Where each spark flies: evenly round the circle, with a little wobble so no two bursts match.
export function sparkPaths(count, rand = Math.random) {
  return Array.from({ length: count }, (_, i) => {
    const angle = (i / count) * Math.PI * 2 + (rand() - 0.5) * 0.6;
    const dist = 34 + rand() * 30;
    return { dx: Math.cos(angle) * dist, dy: Math.sin(angle) * dist, size: 5 + Math.round(rand() * 4), delay: Math.round(rand() * 50) };
  });
}

// The pressed element, or null when the click shouldn't animate (disabled, or not a control).
export function pressTarget(node) {
  const el = node && node.closest ? node.closest(PRESSABLE) : null;
  if (!el || el.disabled || el.getAttribute('aria-disabled') === 'true') return null;
  return el;
}

function ripple(el, x, y) {
  const box = el.getBoundingClientRect();
  if (getComputedStyle(el).position === 'static') el.style.position = 'relative';
  const clip = document.createElement('span');
  clip.className = 'fx-clip';
  const wave = document.createElement('span');
  wave.className = 'fx-ripple';
  const size = Math.max(box.width, box.height) * 1.6;
  wave.style.width = `${size}px`;
  wave.style.height = `${size}px`;
  wave.style.left = `${x - box.left - size / 2}px`;
  wave.style.top = `${y - box.top - size / 2}px`;
  clip.append(wave);
  el.append(clip);
  wave.animate(
    [{ transform: 'scale(.05)', opacity: 0.75 }, { opacity: 0.5, offset: 0.45 }, { transform: 'scale(1)', opacity: 0 }],
    { duration: 700, easing: 'cubic-bezier(.22, .9, .35, 1)' },
  ).finished.finally(() => clip.remove());
}

// A soft ring that swells off the button's edge and fades: every press, every button.
function ring(el) {
  const box = el.getBoundingClientRect();
  if (box.width < 4 || box.height < 4) return;
  const halo = document.createElement('span');
  halo.className = 'fx-ring';
  halo.style.left = `${box.left}px`;
  halo.style.top = `${box.top}px`;
  halo.style.width = `${box.width}px`;
  halo.style.height = `${box.height}px`;
  halo.style.borderRadius = getComputedStyle(el).borderRadius;
  document.body.append(halo);
  const grow = 14;
  halo.animate(
    [{ transform: 'scale(1)', opacity: 0.85 }, { transform: `scale(${(box.width + grow * 2) / box.width}, ${(box.height + grow * 2) / box.height})`, opacity: 0 }],
    { duration: 600, easing: 'cubic-bezier(.16, 1, .3, 1)' },
  ).finished.finally(() => halo.remove());
}

function sparks(el, x, y) {
  sparkPaths(8).forEach((s, i) => {
    const dot = document.createElement('span');
    dot.className = 'fx-spark';
    dot.style.left = `${x}px`;
    dot.style.top = `${y}px`;
    dot.style.width = `${s.size}px`;
    dot.style.height = `${s.size}px`;
    dot.style.background = SPARK_COLOURS[i % SPARK_COLOURS.length];
    dot.style.color = SPARK_COLOURS[i % SPARK_COLOURS.length];
    document.body.append(dot);
    dot.animate(
      [
        { transform: 'translate(-50%, -50%) scale(.4)', opacity: 1 },
        { transform: `translate(calc(-50% + ${s.dx * 0.7}px), calc(-50% + ${s.dy * 0.7}px)) scale(1.1)`, opacity: 1, offset: 0.45 },
        { transform: `translate(calc(-50% + ${s.dx}px), calc(-50% + ${s.dy}px)) scale(.2)`, opacity: 0 },
      ],
      { duration: 700, delay: s.delay, easing: 'cubic-bezier(.2, .8, .3, 1)', fill: 'backwards' },
    ).finished.finally(() => dot.remove());
  });
}

export function installClickEffects(root = document) {
  const calm = window.matchMedia('(prefers-reduced-motion: reduce)');
  const onDown = (e) => {
    if (calm.matches || e.button > 0) return;
    const el = pressTarget(e.target);
    if (!el) return;
    el.animate(
      [{ scale: 1 }, { scale: 0.94, offset: 0.3 }, { scale: 1.02, offset: 0.7 }, { scale: 1 }],
      { duration: 420, easing: 'cubic-bezier(.2, 1.25, .3, 1)' },
    );
    ring(el);
    if (!el.matches(NO_RIPPLE)) ripple(el, e.clientX, e.clientY);
    if (el.matches(SPARKY)) sparks(el, e.clientX, e.clientY);
  };
  root.addEventListener('pointerdown', onDown, { passive: true });
  return () => root.removeEventListener('pointerdown', onDown);
}
