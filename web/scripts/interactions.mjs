// Drive selection and expand/collapse in a real browser, check the results, take screenshots.   Run:  npm run check:ui
import { preview } from 'vite';
import { chromium } from 'playwright';
import { mkdirSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('..', import.meta.url));
const out = fileURLToPath(new URL('../../docs/design/screenshots/', import.meta.url));
mkdirSync(out, { recursive: true });

const server = await preview({ root, preview: { port: 4318, strictPort: false } });
const url = server.resolvedUrls.local[0];
const browser = await chromium.launch();
const problems = [];
let checks = 0;
const check = (ok, what) => {
  checks += 1;
  if (!ok) problems.push(what);
};

async function open(width, height) {
  const page = await browser.newPage({ viewport: { width, height } });
  page.on('console', (m) => ['error', 'warning'].includes(m.type()) && problems.push(`console: ${m.text()}`));
  page.on('pageerror', (e) => problems.push(`page error: ${e.message}`));
  await page.goto(url, { waitUntil: 'networkidle' });
  await page.waitForSelector('.timeline-chart svg');
  await settle(page);
  return page;
}
const settle = (page) => page.waitForTimeout(500);
const shot = (page, name) => page.screenshot({ path: `${out}${name}.png`, fullPage: true });

const title = (page) => page.locator('#forecast-title').innerText();
const cardName = async (page) =>
  (await page.locator('.map-card h3').count()) ? (await page.locator('.map-card h3').innerText()) : '';
const mapLabel = (page, name) => page.locator('.map-chart svg text', { hasText: new RegExp(`^${name}$`) }).first();
const width = (page, selector) => page.locator(selector).evaluate((el) => el.getBoundingClientRect().width);
const overflow = (page) =>
  page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
/** Panels whose content does not fit. The expanded tables scroll inside their own boxes on purpose. */
const clipped = (page) =>
  page.evaluate(() =>
    [...document.querySelectorAll('.panel')]
      .filter((el) => el.scrollHeight > el.clientHeight + 1 || el.scrollWidth > el.clientWidth + 1)
      .map((el) => `${el.className} ${el.scrollWidth}x${el.scrollHeight} in ${el.clientWidth}x${el.clientHeight}`),
  );

/** Pairs of map texts on one line with almost no gap: they would read as one label. */
const crowded = (page) =>
  page.evaluate(() => {
    const texts = [...document.querySelectorAll('.map-chart svg text')].map((el) => ({
      text: el.textContent,
      box: el.getBoundingClientRect(),
    }));
    const found = [];
    for (let i = 0; i < texts.length; i++) {
      for (let j = i + 1; j < texts.length; j++) {
        const [a, b] = [texts[i].box, texts[j].box];
        const sameLine = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > 5;
        const gap = Math.max(a.left, b.left) - Math.min(a.right, b.right);
        if (sameLine && gap < 12) found.push(`"${texts[i].text}" and "${texts[j].text}"`);
      }
    }
    return found;
  });
const focusLost = (page) => page.evaluate(() => !document.activeElement || document.activeElement === document.body);
const hasForecastMonth = (page) =>
  page.evaluate(() => [...document.querySelectorAll('.forecast-chart svg text')].some((t) => t.textContent === '2026-11'));

/** Numbers, names and headings broken across lines in the middle of a word or figure. */
const brokenWords = (page) =>
  page.evaluate(() => {
    const found = [];
    for (const cell of document.querySelectorAll('.data-table th, .data-table td')) {
      const walker = document.createTreeWalker(cell, NodeFilter.SHOW_TEXT);
      for (let node = walker.nextNode(); node; node = walker.nextNode()) {
        // a piece with no space, dash or hyphen must sit on one line
        for (const match of node.textContent.matchAll(/[^\s–-]+/g)) {
          const range = document.createRange();
          range.setStart(node, match.index);
          range.setEnd(node, match.index + match[0].length);
          const tops = new Set([...range.getClientRects()].map((r) => Math.round(r.top)));
          if (tops.size > 1) found.push(match[0]);
        }
      }
    }
    return [...new Set(found)].slice(0, 6);
  });

/** Table boxes that need sideways scrolling. */
const sideways = (page) =>
  page.evaluate(() =>
    [...document.querySelectorAll('.detail-box')]
      .filter((el) => el.scrollWidth > el.clientWidth + 1)
      .map((el) => `${el.ariaLabel}: ${el.scrollWidth} in ${el.clientWidth}`),
  );

/** Click the empty corner of the map opposite the card. */
async function clickEmptyMap(page) {
  const box = await page.locator('.map-chart').boundingBox();
  const cardLeft = await page.locator('.map-card-left').count();
  await page.mouse.click(box.x + (cardLeft ? box.width - 6 : 6), box.y + box.height - 6);
  await settle(page);
}

// ------------------------------------------------------------ desktop
const page = await open(1440, 900);
check((await title(page)).startsWith('National'), 'starts on the national view');
check((await cardName(page)) === '', 'no card at start');
check((await crowded(page)).length === 0, `1440 map labels crowd: ${(await crowded(page)).join('; ')}`);
check(await hasForecastMonth(page), '1440: the forecast month is on the axis');

await mapLabel(page, 'Khovd').click();
await settle(page);
check((await cardName(page)).startsWith('Khovd'), 'click on a map label selects the unit');
check((await title(page)).startsWith('Khovd'), 'right panel switches to the unit');
check((await page.locator('#summary-title').innerText()) === 'Khovd', 'left panel switches to the unit');
const card = await page.locator('.map-card').innerText();
for (const part of ['Price', 'Monthly change', 'Rank', 'of 22', 'Unchanged, of']) {
  check(card.includes(part), `card shows ${part}`);
}
check((await page.locator('tr.selected').innerText()).includes('Khovd'), 'ranked list marks the selected unit');
await shot(page, 'home_selected');
check((await clipped(page)).length === 0, `selected: ${(await clipped(page)).join('; ')}`);

await clickEmptyMap(page);
check((await cardName(page)) === '' && (await title(page)).startsWith('National'), 'click on empty map resets');

// a click on the polygon itself, away from its label
const label = await mapLabel(page, 'Ömnögovi').boundingBox();
await page.mouse.click(label.x + label.width / 2, label.y + label.height + 30);
await settle(page);
check((await cardName(page)).startsWith('Ömnögovi'), 'click on a polygon selects it');
await page.locator('.map-card button', { hasText: 'National' }).click();
await settle(page);
check((await cardName(page)) === '', 'National button on the card resets');

// Ulaanbaatar: the pin, then the label
const pin = await page.evaluate(() => {
  const chart = document.querySelector('.map-chart');
  const found = [...chart.querySelectorAll('svg path')].find((p) =>
    /^matrix\(5\.5,0,0,5\.5,/.test(p.getAttribute('transform') ?? ''),
  );
  if (!found) return null;
  const box = found.getBoundingClientRect();
  return { x: box.x + box.width / 2, y: box.y + box.height / 2 };
});
check(pin !== null, 'Ulaanbaatar has a pin');
if (pin) {
  await page.mouse.click(pin.x + 8, pin.y + 4); // a near miss still counts
  await settle(page);
  check((await cardName(page)).startsWith('Ulaanbaatar'), 'click at the Ulaanbaatar pin selects it');
  await shot(page, 'home_selected_ub');
  await clickEmptyMap(page);
}
await mapLabel(page, 'Ulaanbaatar').click();
await settle(page);
check((await cardName(page)).startsWith('Ulaanbaatar'), 'click on the Ulaanbaatar label selects it');
await clickEmptyMap(page);

// keyboard: a name in the ranked list
await page.locator('.rank .row-button', { hasText: 'Dornod' }).focus();
await page.keyboard.press('Enter');
await settle(page);
check((await cardName(page)).startsWith('Dornod'), 'keyboard selects from the ranked list');
await page.locator('.area-left .small-button', { hasText: 'National' }).click();
await settle(page);
check((await title(page)).startsWith('National'), 'National button in the left panel resets');
check(!(await focusLost(page)), 'focus stays on the page after the left National button');

// expand and collapse
const before = { left: await width(page, '.area-left'), right: await width(page, '.area-right') };
const mapBefore = await width(page, '.area-map');
// click and sample from inside the page, frame by frame: from outside, the transition is over too soon to see
const frames = await page.evaluate(
  () =>
    new Promise((done) => {
      const right = document.querySelector('.area-right');
      const seen = [];
      const start = performance.now();
      document.querySelector('.area-right button[aria-expanded="false"]').click();
      const tick = () => {
        seen.push(right.getBoundingClientRect().width);
        if (performance.now() - start < 400) requestAnimationFrame(tick);
        else done(seen);
      };
      requestAnimationFrame(tick);
    }),
);
await settle(page);
const wide = { left: await width(page, '.area-left'), right: await width(page, '.area-right') };
const frame = await width(page, '.dashboard');
check(Math.abs(wide.right / frame - 0.6) < 0.01, `expanded panel is about 60% (${(wide.right / frame).toFixed(3)})`);
check(wide.left <= 46, `left panel is a rail (${wide.left}px)`);
check((await width(page, '.area-map')) < mapBefore, 'map shrinks');
const between = frames.filter((w) => w > before.right + 5 && w < wide.right - 5);
check(between.length >= 2, `width is animated (${between.length} frames between ${before.right} and ${wide.right})`);
check(await page.locator('.rail').isVisible(), 'rail is visible');
check((await page.locator('.area-bottom').isVisible()), 'bottom panel stays');
check((await page.locator('.detail-lower tbody tr').count()) === 4 + 5 + 22, 'method, hypothesis and unit rows');
check((await page.locator('.area-right').innerText()).includes('not in sample data'), 'hypotheses are not invented');
await shot(page, 'home_expanded');
check((await sideways(page)).length === 0, `expanded tables cut: ${(await sideways(page)).join('; ')}`);
check((await clipped(page)).length === 0, `expanded: ${(await clipped(page)).join('; ')}`);

await page.locator('.detail-lower .row-button', { hasText: 'Selenge' }).click();
await settle(page);
check((await title(page)).startsWith('Selenge'), 'unit table selects a unit');
check((await cardName(page)).startsWith('Selenge'), 'card follows in the expanded layout');
await shot(page, 'home_expanded_selected');
check((await clipped(page)).length === 0, `expanded and selected: ${(await clipped(page)).join('; ')}`);

await page.locator('.rail button[aria-label="Back to national"]').click();
await settle(page);
check((await title(page)).startsWith('National'), 'rail button returns to national');
check(!(await focusLost(page)), 'focus stays on the page after the rail National button');
await page.locator('.rail button[aria-label="Restore summary panel"]').click();
await settle(page);
check(!(await focusLost(page)), 'focus stays on the page after restoring from the rail');
await page.locator('.area-right button[aria-expanded="false"]').click();
await settle(page);
await page.locator('.area-right button[aria-expanded="true"]').click();
await settle(page);
check(Math.abs((await width(page, '.area-right')) - before.right) < 1, 'collapse restores the right panel');
check(Math.abs((await width(page, '.area-left')) - before.left) < 1, 'collapse restores the left panel');

// proposed event text and card links
await page.locator('.event-name').first().hover();
check((await page.locator('.event-card:visible').innerText()).includes('Proposed text'), 'event note is marked proposed');
const links = await page.locator('a.card-link').evaluateAll((all) => all.map((a) => a.href));
check(links.length === 3, `one card link per chart (${links.length})`);
for (const href of new Set(links)) {
  const response = await page.request.get(href);
  check(response.ok() && (await response.text()).includes('Interview card'), `card opens: ${href}`);
}
await page.close();

// ------------------------------------------------------------ other sizes
for (const [name, w, h] of [
  ['laptop', 1366, 768],
  ['projector', 1280, 720],
  ['narrow', 1180, 800],
  ['phone', 390, 844],
]) {
  const other = await open(w, h);
  if (w >= 1000) check((await crowded(other)).length === 0, `${name} map labels crowd: ${(await crowded(other)).join('; ')}`);
  check(await hasForecastMonth(other), `${name}: the forecast month is on the axis`);
  await other.locator('.rank .row-button', { hasText: 'Khovd' }).click();
  await settle(other);
  check((await cardName(other)).startsWith('Khovd'), `${name}: selects`);
  check((await overflow(other)) <= 0, `${name} selected: page scrolls sideways by ${await overflow(other)}px`);
  await shot(other, `${name}_selected`);
  await other.locator('.area-right button[aria-expanded]').click();
  await settle(other);
  check((await overflow(other)) <= 0, `${name} expanded: page scrolls sideways by ${await overflow(other)}px`);
  check((await clipped(other)).length === 0, `${name} expanded: ${(await clipped(other)).join('; ')}`);
  await shot(other, `${name}_expanded`);
  check((await brokenWords(other)).length === 0, `${name} words broken: ${(await brokenWords(other)).join(' | ')}`);
  check((await sideways(other)).length === 0, `${name} tables cut: ${(await sideways(other)).join('; ')}`);
  check(await hasForecastMonth(other), `${name} expanded: the forecast month is on the axis`);
  await other.close();
}

await browser.close();
await server.close();
console.log(`${checks} checks, ${problems.length} problems`);
for (const line of problems) console.log(`  ${line}`);
process.exit(problems.length ? 1 : 0);
