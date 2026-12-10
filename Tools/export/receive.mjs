// A throwaway receiver for the exports made in the browser sim's page: the page
// posts each .glb here (into models/) and the cockpit layouts as cockpits.json
// (into Content/Data). It also hands the page this folder's *-page.js scripts,
// so a page can run one with
//   await import('http://127.0.0.1:4399/cockpit-page.js')
// This computer only. Stop it when the export is done.
import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';
import { DATA, HERE } from './lib.mjs';

const dir = path.join(HERE, 'models');
fs.mkdirSync(dir, { recursive: true });
http
  .createServer((req, res) => {
    // The browser sim runs on a local port (npm run dev, or a second copy).
    const origin = req.headers.origin ?? '';
    if (/^http:\/\/(127\.0\.0\.1|localhost):\d+$/.test(origin)) res.setHeader('Access-Control-Allow-Origin', origin);
    res.setHeader('Access-Control-Allow-Methods', 'GET, POST');
    res.setHeader('Access-Control-Allow-Headers', 'content-type');
    if (req.method === 'OPTIONS') return res.end();
    const page = /^\/([a-z]+-page\.js)(\?.*)?$/.exec(req.url)?.[1];
    if (req.method === 'GET' && page && fs.existsSync(path.join(HERE, page))) {
      res.setHeader('content-type', 'text/javascript');
      return res.end(fs.readFileSync(path.join(HERE, page)));
    }
    const glb = /^\/([a-z0-9_]+\.glb)$/.exec(req.url)?.[1];
    const json = /^\/(cockpits\.json)$/.exec(req.url)?.[1];
    if (req.method !== 'POST' || !(glb || json)) {
      res.statusCode = 404;
      return res.end();
    }
    const chunks = [];
    req.on('data', (c) => chunks.push(c));
    req.on('end', () => {
      const buf = Buffer.concat(chunks);
      const file = glb ? path.join(dir, glb) : path.join(DATA, json);
      fs.writeFileSync(file, buf);
      console.log(path.basename(file), buf.length);
      res.end('ok');
    });
  })
  .listen(4399, '127.0.0.1', () => console.log('listening on 127.0.0.1:4399'));
