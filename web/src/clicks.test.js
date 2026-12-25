import { test } from 'node:test';
import assert from 'node:assert/strict';
import { sparkPaths, pressTarget } from './clicks.js';

test('sparks fly out all round, not in one clump', () => {
  let n = 0;
  const steady = () => ((n = (n * 9301 + 49297) % 233280) / 233280);
  const paths = sparkPaths(8, steady);
  assert.equal(paths.length, 8);
  for (const p of paths) {
    const d = Math.hypot(p.dx, p.dy);
    assert.ok(d >= 34 && d <= 64, `distance ${d}`);
    assert.ok(p.size >= 5 && p.size <= 9);
  }
  const quadrants = new Set(paths.map((p) => `${p.dx > 0}${p.dy > 0}`));
  assert.equal(quadrants.size, 4);
});

test('disabled controls and plain text do not animate', () => {
  const button = (disabled) => ({ disabled, getAttribute: () => null });
  const live = button(false), dead = button(true);
  assert.equal(pressTarget({ closest: () => live }), live);
  assert.equal(pressTarget({ closest: () => dead }), null);
  assert.equal(pressTarget({ closest: () => null }), null);
  assert.equal(pressTarget(null), null);
});
