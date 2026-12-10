// Keeps the browser's drawing of the bridge console's test scenes as the
// reference for Tools/parity/bridge.cpp. The drawing needs a real canvas, so
// it is done by Tools/export/bridge-page.js in a browser; this serves that
// script and the scenes, waits for the result, and writes
//   Tools/parity/reference-bridge.json   words, and where each picture lies
//   Tools/parity/reference-bridge.bin    the pictures, RGBA
//
//   node Tools/export/bridge.mjs
import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';
import { HERE, PROJECT, write } from './lib.mjs';

const PARITY = path.join(PROJECT, 'Tools', 'parity');
const serve = {
  '/page.js': ['text/javascript', path.join(HERE, 'bridge-page.js')],
  '/scenes.json': ['application/json', path.join(PARITY, 'bridge-scenes.json')],
};

const server = http.createServer((req, res) => {
  res.setHeader('Access-Control-Allow-Origin', '*');
  const file = serve[req.url.split('?')[0]];
  if (file) {
    res.setHeader('Content-Type', file[0]);
    res.end(fs.readFileSync(file[1]));
    return;
  }
  if (req.method !== 'POST' || req.url !== '/result') {
    res.statusCode = 404;
    res.end();
    return;
  }
  const parts = [];
  req.on('data', (d) => parts.push(d));
  req.on('end', () => {
    const got = JSON.parse(Buffer.concat(parts).toString('utf8'));
    const pixels = [];
    const images = {};
    let at = 0;
    for (const [name, im] of Object.entries(got.images)) {
      const data = Buffer.from(im.data, 'base64');
      images[name] = { w: im.w, h: im.h, at };
      pixels.push(data);
      at += data.length;
    }
    write(path.join(PARITY, 'reference-bridge.bin'), Buffer.concat(pixels));
    write(path.join(PARITY, 'reference-bridge.json'), { images, labels: got.labels, words: got.words, targets: got.targets });
    res.end('ok');
    server.close();
  });
});
server.listen(8765, '127.0.0.1', () => console.log('waiting for the browser on http://127.0.0.1:8765'));
setTimeout(() => {
  console.error('no pictures arrived');
  process.exit(1);
}, 600000).unref();
