// Writes the AI traffic's data for the Unreal game from the browser's:
//   Content/Data/traffic.json   the shipping lanes (world/traffic-routes.js)
//   Content/Data/ships.bin      the nine low-poly ship models
//                               (world/traffic-view.js), vertex coloured
//
//   node Tools/export/traffic.mjs
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import { DATA, SHIPSIM, load, write } from './lib.mjs';

const THREE = await import(pathToFileURL(path.join(SHIPSIM, 'node_modules', 'three', 'build', 'three.module.js')).href);
const { ROUTES } = await load('world/traffic-routes.js');
const { TRAFFIC_TYPES } = await load('sim/traffic.js');
const { TrafficView } = await load('world/traffic-view.js');

write(path.join(DATA, 'traffic.json'), {
  routes: ROUTES.map((r) => ({
    name: r.name,
    pts: r.pts.map((p) => [p.x, p.z]),
    types: Object.entries(r.types), // order matters: the sim picks by it
    oneWay: r.oneWay ?? 0,
    keepRight: r.keepRight ?? 0,
    channel: r.channel ?? 0,
    weight: r.weight ?? 1,
  })),
});

// int32 kinds, then each in TRAFFIC_TYPES order: int32 vertices (a plain
// triangle list), float32 position[3n], normal[3n], linear colour[3n].
// Model axes: x starboard, y up (0 at the waterline), z aft.
const view = new TrafficView(new THREE.Scene(), null, TRAFFIC_TYPES);
const int32 = (v) => Buffer.from(Int32Array.of(v).buffer);
const floats = (a) => Buffer.from(Float32Array.from(a.array).buffer);
const names = Object.keys(TRAFFIC_TYPES);
const parts = [int32(names.length)];
for (const name of names) {
  const g = view.kinds[name].mesh.geometry;
  const { position, normal, color } = g.attributes;
  parts.push(int32(position.count), floats(position), floats(normal), floats(color));
  g.computeBoundingBox();
  const size = g.boundingBox.getSize(new THREE.Vector3());
  console.log(`  ${name}: ${position.count / 3} triangles, ${size.z.toFixed(0)} x ${size.x.toFixed(0)} x ${size.y.toFixed(0)} m`);
}
write(path.join(DATA, 'ships.bin'), Buffer.concat(parts));
