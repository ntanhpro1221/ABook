// Real Chromium hit-testing for the "Đang nghe thử" bar (gallery desktop/music-library-previewing).
// The DOM test cannot lay anything out. Chromium checks the reserved footer and complete last row, then hit-tests every padding/gap
// point: elementFromPoint lands inside [data-preview-bar], and a real click neither opens a track nor stops the preview.
// Negative controls must detect an overlapping footer and pointer pass-through before healthy interaction resumes.
// A click on the bar body opens the previewing track. The title line wraps (no ellipsis).
// node scripts/check_preview_bar.mjs --dist <gallery build> --out <evidence dir>
import assert from "node:assert/strict";
import { mkdirSync, writeFileSync } from "node:fs";
import path from "node:path";
import { parseArgs, findBrowser, serve, launch, connect, openPage, waitUntil, evaluate, STILL } from "./gallery_browser.mjs";

const args = parseArgs(process.argv.slice(2));
assert(args.out && args.dist, "--dist and --out are required");
mkdirSync(args.out, { recursive: true });
const local = await serve(args.dist);
let browser, cdp;
const results = [];
const id = "desktop/music-library-previewing";
try {
  browser = await launch(findBrowser(args.browser), { softwareRendering: true });
  cdp = await connect(browser.endpoint);
  for (const [width, height] of [[1280, 900], [420, 860]]) {
    for (const theme of ["light", "dark"]) {
      const page = await openPage(cdp, { width, height, scale: 2, mobile: false, theme });
      const sid = page.sessionId;
      try {
        await cdp.send("Page.navigate", { url: `${local.base}?frame=${id}&theme=${theme}` }, sid);
        await waitUntil(cdp, sid, "Boolean(window.__gallery?.ready && document.querySelector('[data-preview-bar]'))", 30000, id);
        await evaluate(cdp, sid, "document.fonts.ready");
        await evaluate(cdp, sid, STILL);
        const docked = await evaluate(cdp, sid, "Boolean(document.querySelector('[data-music-footer] [data-preview-bar]'))");
        let footerEvidence;
        if (docked) {
          await evaluate(cdp, sid, "(() => { const s = document.querySelector('[data-music-scroll]'); s.scrollTop = s.scrollHeight; })()");
          await evaluate(cdp, sid, STILL);
          await waitUntil(cdp, sid, "(() => { const s = document.querySelector('[data-music-scroll]'); return s.scrollHeight - s.clientHeight - s.scrollTop <= 1; })()", 5000, "the last music rows are reached");
          const measureFooter = () => evaluate(cdp, sid, `(() => {
            const s = document.querySelector('[data-music-scroll]').getBoundingClientRect();
            const f = document.querySelector('[data-music-footer]').getBoundingClientRect();
            const v = document.querySelector('[data-music-viewport]').getBoundingClientRect();
            const rows = [...document.querySelectorAll('[data-music-scroll] [role=listitem], [data-music-scroll] li')];
            const last = rows.at(-1)?.getBoundingClientRect();
            return { scrollTop: s.top, scrollBottom: s.bottom, footerTop: f.top, footerBottom: f.bottom,
              viewportBottom: v.bottom, windowBottom: window.innerHeight, rowCount: rows.length,
              lastTop: last?.top, lastBottom: last?.bottom };
          })()`);
          const footerFits = (e) => e.rowCount > 0 && e.lastTop >= e.scrollTop - 0.5 && e.lastBottom <= e.scrollBottom + 0.5
            && e.scrollBottom <= e.footerTop + 0.5 && e.footerBottom <= e.viewportBottom + 0.5 && e.viewportBottom <= e.windowBottom + 0.5;
          footerEvidence = await measureFooter();
          assert(footerFits(footerEvidence), `${width}x${height} ${theme}: the complete last row and footer must fit without overlap: ${JSON.stringify(footerEvidence)}`);
          // Prove the layout assertion detects a footer shifted over the list.
          try {
            await evaluate(cdp, sid, "document.querySelector('[data-music-footer]').style.transform = 'translateY(-16px)'");
            assert.equal(footerFits(await measureFooter()), false, "negative control: overlapping footer must fail");
          } finally {
            await evaluate(cdp, sid, "document.querySelector('[data-music-footer]').style.removeProperty('transform')");
          }
          assert(footerFits(await measureFooter()), "footer layout recovers after the negative control");
        }
        const info = await evaluate(cdp, sid, `(() => {
          const bar = document.querySelector('[data-preview-bar]');
          const body = bar.querySelector('[data-preview-open]');
          const stop = [...bar.querySelectorAll('button')].find((b) => b !== body);
          const b = bar.getBoundingClientRect(), o = body.getBoundingClientRect(), s = stop.getBoundingClientRect();
          const cy = b.y + b.height / 2;
          // Phần đệm trái, phần đệm trên/dưới (giữa thân), khe giữa thân và nút dừng, phần đệm phải.
          const points = {
            padLeft: [b.x + (o.x - b.x) / 2, cy],
            padTop: [o.x + o.width / 2, b.y + (o.y - b.y) / 2],
            padBottom: [o.x + o.width / 2, o.bottom + (b.bottom - o.bottom) / 2],
            gap: [o.right + (s.x - o.right) / 2, cy],
            padRight: [s.right + (b.right - s.right) / 2, cy],
          };
          const out = {};
          for (const [name, [x, y]] of Object.entries(points)) {
            const hit = document.elementFromPoint(x, y);
            const under = document.elementsFromPoint(x, y).find((el) => !bar.contains(el) && el.closest('[role=listitem], li') && !el.closest('[data-preview-bar]'));
            out[name] = { x, y, inside: Boolean(hit && bar.contains(hit) && hit !== body && !body.contains(hit) && hit !== stop && !stop.contains(hit)),
              hit: hit ? hit.tagName + '.' + String(hit.className).slice(0, 40) : null, rowUnder: Boolean(under) };
          }
          const line = body.querySelector('span.text-sm') ?? body.querySelector('span');
          const style = getComputedStyle(line);
          return { points: out, body: [o.x + o.width / 2, o.y + o.height / 2], wrap: style.whiteSpace, overflow: style.textOverflow,
            label: body.getAttribute('aria-label'), description: body.getAttribute('aria-description'), text: body.textContent,
            errors: window.__gallery.errors, clip: { x: b.x - 6, y: b.y - 6, width: b.width + 12, height: b.height + 12, scale: 1 } };
        })()`);
        assert.deepEqual(info.errors, [], `${id}: gallery errors`);
        assert.equal(info.label, null, "the bar body is named by its own line (status · title), not a separate aria-label");
        assert.equal(info.description, "Mở", "the bar body describes its action as Mở");
        assert.match(info.text, /^(Đang nghe thử|Đang đệm|Đã tạm dừng)\s·\s./, `bar line: ${info.text}`);
        assert.notEqual(info.wrap, "nowrap", "the title line wraps instead of being cut");
        assert.notEqual(info.overflow, "ellipsis", "the title line is never cut with an ellipsis");
        for (const [name, point] of Object.entries(info.points)) {
          assert(point.inside, `${width}x${height} ${theme} ${name}: the point lands on ${point.hit}, not on the bar's own padding`);
        }
        if (docked) assert(Object.values(info.points).every((p) => !p.rowUnder), "the footer reserves space instead of covering a track row");
        else assert(Object.values(info.points).some((p) => p.rowUnder), `${width}x${height}: a floating bar must be tested over a real track row`);
        // Healthy hit-testing is established above before introducing the fault.
        try {
          await evaluate(cdp, sid, "document.querySelector('[data-preview-bar]').style.pointerEvents = 'none'");
          const leaked = await evaluate(cdp, sid, `(() => {
            const bar = document.querySelector('[data-preview-bar]');
            return ${JSON.stringify(Object.values(info.points).map(({ x, y }) => [x, y]))}.some(([x, y]) => !bar.contains(document.elementFromPoint(x, y)));
          })()`);
          assert(leaked, "negative control: pointer pass-through must be detected");
        } finally {
          await evaluate(cdp, sid, "document.querySelector('[data-preview-bar]').style.removeProperty('pointer-events')");
        }
        assert(await evaluate(cdp, sid, `(() => { const bar = document.querySelector('[data-preview-bar]'); return ${JSON.stringify(Object.values(info.points).map(({ x, y }) => [x, y]))}.every(([x, y]) => bar.contains(document.elementFromPoint(x, y))); })()`), "all padding points recover after the pointer negative control");
        const crop = await cdp.send("Page.captureScreenshot", { format: "png", clip: info.clip }, sid);
        const file = `${id.replaceAll("/", "__")}-${width}-${theme}-bar@2x.png`;
        writeFileSync(path.join(args.out, file), Buffer.from(crop.data, "base64"));
        const viewportFile = `${id.replaceAll("/", "__")}-${width}-${theme}-viewport@2x.png`;
        const viewportShot = await cdp.send("Page.captureScreenshot", { format: "png" }, sid);
        writeFileSync(path.join(args.out, viewportFile), Buffer.from(viewportShot.data, "base64"));
        const realClick = async ([x, y]) => {
          await cdp.send("Input.dispatchMouseEvent", { type: "mousePressed", x, y, button: "left", clickCount: 1, buttons: 1 }, sid);
          await cdp.send("Input.dispatchMouseEvent", { type: "mouseReleased", x, y, button: "left", clickCount: 1, buttons: 0 }, sid);
        };
        const opened = "Boolean([...document.querySelectorAll('[role=dialog]')].find((d) => !d.closest('[aria-hidden=true]')))";
        for (const [name, point] of Object.entries(info.points)) {
          await realClick([point.x, point.y]);
          await evaluate(cdp, sid, "new Promise((r) => setTimeout(r, 150))");
          assert.equal(await evaluate(cdp, sid, opened), false, `${name}: a click on the bar's padding opened a track`);
          assert.equal(await evaluate(cdp, sid, "Boolean(document.querySelector('[data-preview-bar]'))"), true, `${name}: a click on the padding stopped the preview`);
        }
        await realClick(info.body);
        await waitUntil(cdp, sid, opened, 5000, "the bar body opens the previewing track");
        results.push({ width, height, theme, file, viewportFile, points: info.points, text: info.text, docked, footer: footerEvidence,
          negativeControls: { pointerPassThrough: true, ...(docked ? { footerOverlap: true } : {}) } });
        console.log(`PASS ${width}x${height} ${theme}: ${Object.keys(info.points).length} padding points stay in the bar, body opens the track`);
      } catch (error) {
        console.error(await evaluate(cdp, sid, "JSON.stringify({gallery:window.__gallery, text:document.body.innerText.slice(-1500)})"));
        throw error;
      } finally {
        await cdp.send("Target.closeTarget", { targetId: page.targetId });
      }
    }
  }
} finally {
  cdp?.close();
  await browser?.close();
  local.server.close();
  writeFileSync(path.join(args.out, "preview-bar-checks.json"), JSON.stringify(results, null, 2));
}
