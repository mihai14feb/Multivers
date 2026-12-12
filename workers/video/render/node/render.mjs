// Randează o compoziție Remotion și scrie progresul pe stdout, câte un JSON pe linie.
//
//   node render.mjs <folderul remotion> <job.json>
//   node render.mjs <folderul remotion> --prepare     pregătește pachetul web și browserul, fără să randeze
//
// job.json: { compositionId, output, mediaDir, props }
// Fișierele din mediaDir (audio-ul și clipul tăiate de worker) sunt servite pe 127.0.0.1,
// iar props.audioUrl / props.videoUrl sunt nume de fișiere din acel folder.
import { createHash } from 'node:crypto';
import fs from 'node:fs';
import http from 'node:http';
import os from 'node:os';
import { createRequire } from 'node:module';
import path from 'node:path';

const remotionDir = path.resolve(process.argv[2]);
const prepareOnly = process.argv[3] === '--prepare';
const job = prepareOnly ? null : JSON.parse(fs.readFileSync(path.resolve(process.argv[3]), 'utf8'));
const require = createRequire(path.join(remotionDir, 'package.json'));
const { bundle } = require('@remotion/bundler');
const { ensureBrowser, renderMedia, selectComposition } = require('@remotion/renderer');

const say = (event) => process.stdout.write(JSON.stringify(event) + '\n');

// --- pachetul web al șabloanelor, refăcut doar când se schimbă sursele
const sourceHash = () => {
  const hash = createHash('sha1');
  const walk = (dir) => {
    for (const entry of fs.readdirSync(dir, { withFileTypes: true }).sort((a, b) => a.name.localeCompare(b.name))) {
      const full = path.join(dir, entry.name);
      if (entry.isDirectory()) walk(full);
      else hash.update(full).update(fs.readFileSync(full));
    }
  };
  walk(path.join(remotionDir, 'src'));
  hash.update(fs.readFileSync(path.join(remotionDir, 'package.json')));
  return hash.digest('hex').slice(0, 12);
};

const getBundle = async () => {
  const outDir = path.join(remotionDir, 'build', `bundle-${sourceHash()}`);
  if (fs.existsSync(path.join(outDir, 'index.html'))) return outDir;
  say({ step: 'bundle' });
  const tmp = `${outDir}.${process.pid}.tmp`;
  await bundle({ entryPoint: path.join(remotionDir, 'src', 'index.ts'), outDir: tmp });
  fs.rmSync(outDir, { recursive: true, force: true });
  fs.renameSync(tmp, outDir);
  return outDir;
};

// --- server local pentru audio și video (cu Range, cerut de redarea video)
const TYPES = { '.wav': 'audio/wav', '.mp4': 'video/mp4', '.mp3': 'audio/mpeg', '.jpg': 'image/jpeg' };

const serveMedia = (dir) =>
  new Promise((resolve) => {
    const server = http.createServer((req, res) => {
      const name = path.basename(decodeURIComponent((req.url ?? '/').split('?')[0]));
      const file = path.join(dir, name);
      if (!name || !fs.existsSync(file) || !fs.statSync(file).isFile()) {
        res.writeHead(404).end();
        return;
      }
      const size = fs.statSync(file).size;
      const headers = {
        'Content-Type': TYPES[path.extname(name)] ?? 'application/octet-stream',
        'Accept-Ranges': 'bytes',
        'Access-Control-Allow-Origin': '*',
      };
      const range = /^bytes=(\d*)-(\d*)$/.exec(req.headers.range ?? '');
      if (range) {
        const start = range[1] ? Number(range[1]) : Math.max(0, size - Number(range[2]));
        const end = range[1] && range[2] ? Math.min(Number(range[2]), size - 1) : size - 1;
        if (start > end || start >= size) {
          res.writeHead(416, { 'Content-Range': `bytes */${size}` }).end();
          return;
        }
        res.writeHead(206, { ...headers, 'Content-Range': `bytes ${start}-${end}/${size}`, 'Content-Length': end - start + 1 });
        if (req.method === 'HEAD') res.end();
        else fs.createReadStream(file, { start, end }).pipe(res);
        return;
      }
      res.writeHead(200, { ...headers, 'Content-Length': size });
      if (req.method === 'HEAD') res.end();
      else fs.createReadStream(file).pipe(res);
    });
    server.listen(0, '127.0.0.1', () => resolve(server));
  });

const browserExecutable = process.env.REMOTION_BROWSER_EXECUTABLE || undefined;
const browser = browserExecutable ? { browserExecutable, chromeMode: 'chrome-for-testing' } : {};

// Remotion nu acceptă mai multe fire decât nuclee.
const cores = os.availableParallelism();
const concurrency = Math.max(1, Math.min(cores, Number(process.env.MULTIVERS_RENDER_CONCURRENCY) || cores));

const prepare = async () => {
  await getBundle();
  say({ step: 'browser' });
  await ensureBrowser(browser);
  say({ prepared: true, concurrency });
};

const main = async () => {
  if (prepareOnly) return prepare();
  const serveUrl = await getBundle();
  const server = await serveMedia(job.mediaDir);
  const base = `http://127.0.0.1:${server.address().port}`;
  // Numele de fișiere din mediaDir devin adrese ale serverului local.
  const inputProps = { ...job.props };
  for (const key of ['audioUrl', 'videoUrl', 'beforeAudioUrl']) {
    if (inputProps[key]) inputProps[key] = `${base}/${inputProps[key]}`;
  }

  try {
    const composition = await selectComposition({ serveUrl, id: job.compositionId, inputProps, ...browser });
    let last = -1;
    const render = (colorSpace) =>
      renderMedia({
        composition,
        serveUrl,
        inputProps,
        codec: 'h264',
        audioCodec: 'aac',
        pixelFormat: 'yuv420p',
        colorSpace,
        crf: 23,
        imageFormat: 'jpeg',
        x264Preset: process.env.MULTIVERS_RENDER_PRESET || 'veryfast',
        concurrency,
        outputLocation: job.output,
        ...browser,
        onProgress: ({ progress }) => {
          const pct = Math.floor(progress * 100);
          if (pct !== last) {
            last = pct;
            say({ progress: pct });
          }
        },
      });
    // Culori standard pentru HD (BT.709, interval limitat). Fără asta fișierul iese „full range” BT.601 (yuvj420p),
    // pe care unele platforme îl arată spălăcit. MULTIVERS_RENDER_CULOARE=default întoarce comportamentul vechi.
    // Dacă randarea cu BT.709 eșuează (de exemplu un ffmpeg fără filtrul de conversie), se reia o dată ca înainte.
    const colorSpace = process.env.MULTIVERS_RENDER_CULOARE || 'bt709';
    try {
      await render(colorSpace);
    } catch (err) {
      if (colorSpace === 'default') throw err;
      say({ note: 'culoare', fallback: 'default', reason: String(err?.message ?? err).slice(0, 200) });
      last = -1;
      await render('default');
    }
    say({ done: true });
  } finally {
    server.close();
  }
};

main().then(
  () => process.exit(0),
  (err) => {
    say({ error: String(err?.message ?? err) });
    process.exit(1);
  },
);
