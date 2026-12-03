// Prueba e2e del saneado de Markdown (lib/markdown.ts) en Chrome real, sin dependencias npm.
//
// Cómo ejecutarla (desde frontend/):   npm run test:e2e
//   - Levanta `vite` en el puerto 5174 (solo 127.0.0.1) con la página e2e/markdown.html,
//     que NO forma parte del build de producción (vite build solo usa index.html).
//   - Abre Chrome headless con --dump-dom y comprueba el HTML resultante.
//   - Chrome: variable CHROME_PATH o la ruta habitual de Windows/Linux/macOS.
// Código de salida 0 = todo correcto.
import { spawn } from 'node:child_process';
import { existsSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const PORT = 5174;
const URL_PAGE = `http://127.0.0.1:${PORT}/e2e/markdown.html`;

const chrome = [
  process.env.CHROME_PATH,
  'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',
  'C:\\Program Files (x86)\\Google\\Chrome\\Application\\chrome.exe',
  '/usr/bin/google-chrome',
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
].find((p) => p && existsSync(p));
if (!chrome) {
  console.error('No se encontró Chrome. Define CHROME_PATH.');
  process.exit(2);
}

const vite = spawn(process.execPath, [path.join(root, 'node_modules', 'vite', 'bin', 'vite.js'), '--port', String(PORT), '--strictPort'], {
  cwd: root,
  stdio: ['ignore', 'pipe', 'pipe'],
});
let viteLog = '';
vite.stdout.on('data', (d) => (viteLog += d));
vite.stderr.on('data', (d) => (viteLog += d));

async function waitForServer() {
  for (let i = 0; i < 60; i++) {
    try {
      const r = await fetch(URL_PAGE);
      if (r.ok) return;
    } catch {
      /* aún arrancando */
    }
    await new Promise((r) => setTimeout(r, 250));
  }
  throw new Error('vite no arrancó:\n' + viteLog);
}

const failures = [];
const check = (name, ok) => {
  console.log(`${ok ? 'OK  ' : 'FALLO'} ${name}`);
  if (!ok) failures.push(name);
};

try {
  await waitForServer();
  const dom = execFileSync(
    chrome,
    ['--headless=new', '--disable-gpu', '--no-sandbox', '--virtual-time-budget=8000', '--dump-dom', URL_PAGE],
    { encoding: 'utf8', timeout: 60_000, maxBuffer: 10 * 1024 * 1024 },
  );
  const m = dom.match(/<pre id="out">([\s\S]*?)<\/pre>/);
  if (!m || m[1] === 'pending') throw new Error('La página no produjo resultados:\n' + dom.slice(0, 500));
  const unescape = (s) => s.replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/&amp;/g, '&');
  const { out, pwn } = JSON.parse(unescape(m[1]));

  check('elimina <form>/<input>/<button>', !/<(form|input|button)\b/i.test(out.form));
  check('elimina <style>', !/<style\b/i.test(out.style) && /texto/.test(out.style));
  check('elimina el atributo style', !/\sstyle\s*=/i.test(out.styleAttr) && /hola/.test(out.styleAttr));
  check('elimina <img> con src externo (http, https, //)', !/<img\b/i.test(out.imgExternal));
  check('conserva <img> con data:', /<img\b[^>]*src="data:image\/png/i.test(out.imgLocal));
  const anchors = out.link.match(/<a\b[^>]*>/gi) ?? [];
  check('hay enlaces', anchors.length === 2);
  check('enlaces con rel="noopener noreferrer"', anchors.every((a) => /rel="noopener noreferrer"/.test(a)));
  check('enlaces con target="_blank"', anchors.every((a) => /target="_blank"/.test(a)));
  check('elimina <script> y onerror (sin ejecución)', !/<script|onerror/i.test(out.script) && pwn === null);
  check('elimina <textarea>/<select>', !/<(textarea|select|option)\b/i.test(out.textarea));
  check('elimina <video>/<audio>/<source>/<track>, poster y background', !/<(video|audio|source|track)|poster|background/i.test(out.media) && /fin/.test(out.media));
  check('el Markdown normal sigue funcionando', /<h1>Título<\/h1>/.test(out.normal) && /<strong>negrita<\/strong>/.test(out.normal) && /<code>código<\/code>/.test(out.normal));
} catch (err) {
  console.error(String(err));
  failures.push('excepción');
} finally {
  if (process.platform === 'win32') {
    try {
      execFileSync('taskkill', ['/pid', String(vite.pid), '/T', '/F'], { stdio: 'ignore' });
    } catch {
      /* ya terminó */
    }
  } else vite.kill();
}

if (failures.length) {
  console.error(`\n${failures.length} comprobación(es) fallida(s).`);
  process.exit(1);
}
console.log('\nTodo correcto.');
