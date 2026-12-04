import { expect, it } from 'vitest';
import { checkMorph, checkUnderlay, installPlayerProbe, record } from './sheetgeo.mjs';
import { browserAvailable, launch, findBrowser, connect, openPage, evaluate } from './gallery_browser.mjs';

it.skipIf(!browserAvailable)('records trusted Escape before a dialog stops propagation', async () => {
  let browser, cdp;
  try {
    browser = await launch(findBrowser(), { disableGpu: true });
    cdp = await connect(browser.endpoint);
    const page = await openPage(cdp, { width: 1000, height: 700, scale: 1, mobile: false, theme: 'light', isolated: true });
    await evaluate(cdp, page.sessionId, `(${installPlayerProbe.toString()})();window.addEventListener('keydown',e=>e.stopImmediatePropagation(),true);__playerProbe.arm();true`);
    for (const type of ['keyDown', 'keyUp']) await cdp.send('Input.dispatchKeyEvent', { type, key: 'Escape', code: 'Escape', windowsVirtualKeyCode: 27 }, page.sessionId);
    const result = await evaluate(cdp, page.sessionId, `new Promise(resolve=>{const tick=()=>__playerProbe.done?resolve({timedOut:__playerProbe.timedOut,events:__playerProbe.events}):requestAnimationFrame(tick);tick()})`);
    expect(result.timedOut).toBe(false);
    expect(result.events).toContainEqual({ type: 'keydown', trusted: true });
  } finally { cdp?.close(); await browser?.close(); }
}, 30000);

it.skipIf(!browserAvailable)('prepares input before arming the unchanged capture budget', async () => {
  let browser, cdp;
  try {
    browser = await launch(findBrowser(), { disableGpu: true });
    cdp = await connect(browser.endpoint);
    const page = await openPage(cdp, { width: 1000, height: 700, scale: 1, mobile: false, theme: 'light', isolated: true });
    await evaluate(cdp, page.sessionId, `
      window.__probeClock = {now: 0, frames: []};
      Object.defineProperty(performance, 'now', {value: () => __probeClock.now});
      window.requestAnimationFrame = callback => __probeClock.frames.push(callback);
      window.__advanceProbeClock = milliseconds => {
        const end = __probeClock.now + milliseconds;
        while (__probeClock.now < end) {
          __probeClock.now = Math.min(end, __probeClock.now + 16);
          for (const frame of __probeClock.frames.splice(0)) frame(__probeClock.now);
        }
        return true;
      };
      (${installPlayerProbe.toString()})();true
    `);
    const result = await record(cdp, page.sessionId, async () => {
      // Advance only this empty fixture's clock beyond the recording budget
      // during preparation. Production animation time is never overridden.
      await evaluate(cdp, page.sessionId, '__advanceProbeClock(2700)');
      return async () => {
        for (const type of ['keyDown', 'keyUp'])
          await cdp.send('Input.dispatchKeyEvent', { type, key: 'Escape', code: 'Escape', windowsVirtualKeyCode: 27 }, page.sessionId);
        await evaluate(cdp, page.sessionId, '__advanceProbeClock(240)');
      };
    });
    expect(result.timedOut).toBe(false);
    expect(result.events).toContainEqual({ type: 'keydown', trusted: true });
  } finally { cdp?.close(); await browser?.close(); }
}, 30000);

const mini = { x: 0, y: 800, width: 390, height: 60 };
it('waits for finite descendants of a measured surface before declaring capture settled', async () => {
  let browser, cdp;
  try {
    expect(browserAvailable).toBe(true);
    browser = await launch(findBrowser(), { disableGpu: true });
    cdp = await connect(browser.endpoint);
    const page = await openPage(cdp, { width: 1000, height: 700, scale: 1, mobile: false, theme: 'light', isolated: true });
    await evaluate(cdp, page.sessionId, `
      document.body.innerHTML='<div role="dialog" data-state="open" style="height:100px;overflow:hidden"><div id="collapse">Panel</div></div>';
      window.__probeClock = {now: 0, frames: []};
      Object.defineProperty(performance, 'now', {value: () => __probeClock.now});
      window.requestAnimationFrame = callback => __probeClock.frames.push(callback);
      window.__advanceProbeClock = milliseconds => {
        const end = __probeClock.now + milliseconds;
        while (__probeClock.now < end) {
          __probeClock.now = Math.min(end, __probeClock.now + 16);
          for (const frame of __probeClock.frames.splice(0)) frame(__probeClock.now);
        }
        return true;
      };
      // A capped popover can keep the same bounds while its child is collapsing.
      // Only this synthetic fixture controls the clock and animation inventory.
      document.getAnimations = () => __probeClock.now < 400 ? [{playState:'running',effect:{target:document.querySelector('#collapse'),getComputedTiming:()=>({endTime:400})}}] : [];
      (${installPlayerProbe.toString()})();__playerProbe.arm();true
    `);
    for (const type of ['keyDown', 'keyUp'])
      await cdp.send('Input.dispatchKeyEvent', { type, key: 'Escape', code: 'Escape', windowsVirtualKeyCode: 27 }, page.sessionId);
    await evaluate(cdp, page.sessionId, '__advanceProbeClock(240)');
    expect(await evaluate(cdp, page.sessionId, '__playerProbe.done')).toBe(false);
    await evaluate(cdp, page.sessionId, '__advanceProbeClock(240)');
    const result = await evaluate(cdp, page.sessionId, '({done:__playerProbe.done,timedOut:__playerProbe.timedOut,events:__playerProbe.events})');
    expect(result.done).toBe(true);
    expect(result.timedOut).toBe(false);
    expect(result.events).toContainEqual({ type: 'keydown', trusted: true });
  } finally { cdp?.close(); await browser?.close(); }
}, 30000);

const full = { x: 0, y: 0, width: 390, height: 900 };
const frames = Array.from({ length: 11 }, (_, i) => ({ t: i * 16, player: { opacity: 1, visible: Object.fromEntries(Object.keys(mini).map(k => [k, mini[k] + (full[k] - mini[k]) * i / 10])) } }));
it('accepts geometric opening and reversed closing', () => {
  expect(checkMorph(frames, mini, full, true).every(c => c.pass)).toBe(true);
  expect(checkMorph([...frames].reverse(), mini, full, false).every(c => c.pass)).toBe(true);
});
it.each(['jump', 'fade', 'reverse', 'edge-reversal', 'missing', 'wrong-origin'])('rejects %s player animation', kind => {
  const broken = structuredClone(frames);
  if (kind === 'jump') broken.forEach(f => { f.player.visible = full; });
  if (kind === 'fade') broken[4].player.opacity = 0;
  if (kind === 'reverse') broken[5].player.visible.y = 790;
  if (kind === 'edge-reversal') broken[5].player.visible.y = 350;
  if (kind === 'missing') broken.length = 0;
  if (kind === 'wrong-origin') broken[0].player.visible = full;
  expect(checkMorph(broken, mini, full, true).some(c => !c.pass)).toBe(true);
});
const anchors = Object.fromEntries(['frame', 'header', 'text', 'transport', 'secondary'].map(k => [k, full]));
const sheetFrames = Array.from({ length: 11 }, (_, i) => ({ t: i * 16, anchors: structuredClone(anchors), surface: { rect: { x: 0, y: 900 - i * 30, width: 390, height: 300 } } }));
it('accepts vertical sheet over fixed underlay', () => expect(checkUnderlay(sheetFrames, anchors).every(c => c.pass)).toBe(true));
it.each(['push', 'missing', 'horizontal', 'resize', 'static', 'reversal'])('rejects %s sheet regression', kind => {
  const broken = structuredClone(sheetFrames);
  if (kind === 'push') broken[4].anchors.header.y += 0.6;
  if (kind === 'missing') broken[4].anchors.text = null;
  if (kind === 'horizontal') broken[4].surface.rect.x = 1;
  if (kind === 'resize') broken[4].surface.rect.height += 1;
  if (kind === 'static') broken.forEach(f => { f.surface.rect.y = 600; });
  if (kind === 'reversal') broken[5].surface.rect.y = 880;
  expect(checkUnderlay(broken, anchors).some(c => !c.pass)).toBe(true);
});
