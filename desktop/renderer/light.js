'use strict';
// The strands of light behind the first-run screen. How many are lit follows the download.
(() => {
  const canvas = document.getElementById('light');
  const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const fibers = window.Fibers && window.Fibers.createFibers(canvas);
  if (!fibers) return;
  const state = { x: 0.5, y: 0.42, px: 0, py: 0, phase: 0, bass: 0.06, high: 0.1, brightness: 1, reveal: 0, burst: 0, outwards: true };
  let target = 1;
  let working = false;
  let last = 0;
  window.valmaranaLight = {
    progress(share, active) { target = 0.3 + 0.7 * share; working = active; },
    done() { target = 1; working = false; state.burst = 0.001; },
  };
  addEventListener('pointermove', (e) => { state.px = (e.clientX / innerWidth) * 2 - 1; state.py = (e.clientY / innerHeight) * 2 - 1; }, { passive: true });
  function draw(ms) {
    const now = ms / 1000;
    if (now - last > 1 / 40) {
      const dt = Math.min(0.1, now - last);
      last = now;
      state.reveal += (target - state.reveal) * (1 - Math.exp(-1.3 * dt));
      state.outwards = !working;
      state.phase += dt * (working ? -0.5 : 0.14);
      if (state.burst > 0) state.burst = state.burst < 1 ? state.burst + dt * 0.5 : 0;
      fibers.resize(Math.min(0.8, 1500 / canvas.clientWidth));
      fibers.draw(now, state);
    }
    if (!still) requestAnimationFrame(draw);
  }
  if (still) state.reveal = 1;
  requestAnimationFrame(draw);
  if (still) addEventListener('resize', () => requestAnimationFrame(draw));
})();
