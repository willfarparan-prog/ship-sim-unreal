// Shared by the exporters: where the browser sim is, and a do-nothing canvas
// so its boat models (which paint textures) can be built in Node.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

export const HERE = path.dirname(fileURLToPath(import.meta.url));
export const PROJECT = path.resolve(HERE, '..', '..');
export const SHIPSIM = process.env.SHIPSIM_DIR ?? path.join(process.env.HOME, 'Desktop', 'Ship Sim', 'Browser Game');
export const DATA = path.join(PROJECT, 'Content', 'Data');

const ctx2d = new Proxy(function () {}, {
  get: (t, k) => (k === 'measureText' ? () => ({ width: 10 }) : () => ctx2d),
  set: () => true,
  apply: () => ctx2d,
});
const fakeCanvas = () => ({ width: 0, height: 0, style: {}, getContext: () => ctx2d, addEventListener() {} });
globalThis.document ??= { createElement: fakeCanvas, createElementNS: fakeCanvas };

export const load = (rel) => import(pathToFileURL(path.join(SHIPSIM, 'src', rel)).href);

export function write(file, obj) {
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.writeFileSync(file, typeof obj === 'string' || ArrayBuffer.isView(obj) ? obj : JSON.stringify(obj));
  console.log(`wrote ${path.relative(PROJECT, file)} (${(fs.statSync(file).size / 1024).toFixed(0)} KB)`);
}
