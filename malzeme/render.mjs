// Kullanim: node render.mjs <sayfa.html> <cikti.mp4> [fps] [--kareler t1,t2,...  (yalniz PNG kareleri)]
import { createRequire } from 'node:module';
const { chromium } = createRequire(import.meta.url)('playwright');
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { spawn } from 'node:child_process';

const kok = path.dirname(new URL(import.meta.url).pathname);
const tur = { '.html': 'text/html', '.css': 'text/css', '.js': 'text/javascript', '.mjs': 'text/javascript' };
const sunucu = http.createServer((q, r) => {
  const d = path.join(kok, decodeURIComponent(q.url.split('?')[0]));
  if (!d.startsWith(kok) || !fs.existsSync(d)) { r.writeHead(404); return r.end(); }
  r.writeHead(200, { 'content-type': tur[path.extname(d)] || 'application/octet-stream' });
  fs.createReadStream(d).pipe(r);
}).listen(0);
const port = sunucu.address().port;

const sayfa = process.argv[2];
const cikti = process.argv[3];
const fps = +(process.argv[4] > 0 ? process.argv[4] : 30);
const ki = process.argv.indexOf('--kareler');
const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
const s = await b.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
s.on('pageerror', (e) => { console.error('SAYFA HATASI', e.message); process.exit(1); });
await s.goto(`http://127.0.0.1:${port}/${sayfa}`);
await s.waitForFunction('window.hazir === true');
await s.evaluate(() => document.fonts.ready);
const sure = await s.evaluate('window.SURE');

if (ki > 0) {
  fs.mkdirSync(cikti, { recursive: true });
  for (const t of process.argv[ki + 1].split(',').map(Number)) {
    await s.evaluate((t) => window.kare(t), t);
    await s.screenshot({ path: path.join(cikti, `t${t.toFixed(1).padStart(5, '0')}.png`) });
  }
} else {
  const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', String(fps), '-c:v', 'mjpeg', '-i', '-',
    '-c:v', 'libx264', '-preset', 'slow', '-crf', '17', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', cikti], { stdio: ['pipe', 'inherit', 'inherit'] });
  const n = Math.round(sure * fps);
  const t0 = Date.now();
  for (let i = 0; i < n; i++) {
    await s.evaluate((t) => window.kare(t), i / fps);
    const k = await s.screenshot({ type: 'jpeg', quality: 96 });
    if (!ff.stdin.write(k)) await new Promise((r) => ff.stdin.once('drain', r));
    if (i % 150 === 0) console.log(`${i}/${n} kare, ${((Date.now() - t0) / 1000).toFixed(0)} sn`);
  }
  ff.stdin.end();
  await new Promise((r) => ff.on('close', r));
}
await b.close();
sunucu.close();
