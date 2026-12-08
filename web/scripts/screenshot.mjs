// Serve the built site, screenshot it, and report layout faults.   Run:  npm run screenshot
import { preview } from 'vite';
import { chromium } from 'playwright';
import { mkdirSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('..', import.meta.url));
const out = fileURLToPath(new URL('../../docs/design/screenshots/', import.meta.url));
mkdirSync(out, { recursive: true });

const SIZES = [
  { name: 'home_desktop', width: 1440, height: 900 },
  { name: 'home_laptop', width: 1366, height: 768 },
  { name: 'home_projector', width: 1280, height: 720 },
  { name: 'home_narrow', width: 1180, height: 800 },
  { name: 'home_phone', width: 390, height: 844 },
];

const server = await preview({ root, preview: { port: 4317, strictPort: false } });
const url = server.resolvedUrls.local[0];
const browser = await chromium.launch();
let failed = false;

for (const size of SIZES) {
  const page = await browser.newPage({ viewport: { width: size.width, height: size.height } });
  const errors = [];
  page.on('console', (m) => ['error', 'warning'].includes(m.type()) && errors.push(m.text()));
  page.on('pageerror', (e) => errors.push(e.message));
  await page.goto(url, { waitUntil: 'networkidle' });
  await page.waitForSelector('.timeline-chart svg');
  await page.waitForTimeout(900); // chart animation
  await page.screenshot({ path: `${out}${size.name}.png`, fullPage: true });

  const report = await page.evaluate(() => {
    const clipped = [...document.querySelectorAll('.panel, .rank-scroll')]
      .filter((el) => el.scrollHeight > el.clientHeight + 1 || el.scrollWidth > el.clientWidth + 1)
      .map((el) => `${el.className}: content ${el.scrollWidth}x${el.scrollHeight} in ${el.clientWidth}x${el.clientHeight}`);
    const cut = [...document.querySelectorAll('.event-name')]
      .filter((el) => el.scrollWidth > el.clientWidth + 1)
      .map((el) => `event name cut off: ${el.textContent}`);
    const mapText = document.querySelector('.map-chart')?.textContent ?? '';
    const names = [...document.querySelectorAll('.rank tbody th')].map((el) => el.textContent);
    return {
      named: `${names.filter((n) => mapText.includes(n)).length} of ${names.length} units named on the map`,
      page: `${document.documentElement.scrollWidth}x${document.documentElement.scrollHeight}`,
      clipped: [...clipped, ...cut],
    };
  });
  console.log(`${size.name} ${size.width}x${size.height}: page ${report.page}, ${report.named}`);
  for (const line of report.clipped) console.log(`  overflow  ${line}`);
  for (const line of errors) console.log(`  console   ${line}`);
  failed ||= errors.length > 0;

  if (size.name === 'home_desktop') {
    await page.locator('.event-name').first().hover();
    await page.screenshot({ path: `${out}home_desktop_event_hover.png` });
  }
  await page.close();
}

await browser.close();
await server.close();
process.exit(failed ? 1 : 0);
