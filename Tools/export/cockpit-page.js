// Run in the browser sim's page (npm run dev), with Tools/export/receive.mjs
// listening, to export every boat's helm (the browser's src/cockpit):
//   await import('http://127.0.0.1:4399/cockpit-page.js')
//
// For each boat it saves
//   models/cockpit_<boat>.glb       the consoles, bezels, chairs: everything that stays put
//   models/cockpit_<boat>_p<k>.glb  each moving control, in its own frame (pivot at the origin)
// and Content/Data/cockpits.json: the helm's eye and look, and where each
// screen and moving part goes. Matrices are the browser's (metres, x starboard,
// y up, bow to -z, from the keel baseline), column-major; the game turns them
// into Unreal's axes the way it does the boats (ShipData::ToUE). Meshes are
// turned like the boat models, so they import into the same frame.
const O = location.origin;
const src = await (await fetch(`${O}/src/vessels/vessel.js`)).text();
// The same copy of three.js the sim's own modules load.
const THREE = await import(O + /from\s+"([^"]*three\.js[^"]*)"/.exec(src)[1]);
const { GLTFExporter } = await import(`${O}/node_modules/three/examples/jsm/exporters/GLTFExporter.js`);
const { mergeGeometries } = await import(`${O}/node_modules/three/examples/jsm/utils/BufferGeometryUtils.js`);
const { FLEET } = await import(`${O}/src/vessels/fleet.js`);
const { buildModel } = await import(`${O}/src/vessels/vessel.js`);
const { Cockpit } = await import(`${O}/src/cockpit/cockpit.js`);

const turn = new THREE.Matrix4().makeRotationY(-Math.PI / 2);
const round = (m) => m.elements.map((x) => +x.toFixed(6));

/** The meshes under `root` as one group, in root's frame, one mesh per material; `skip(o)` leaves a subtree out. */
function flatten(root, name, skip) {
  const out = new THREE.Group();
  out.name = name;
  const inv = new THREE.Matrix4().copy(root.matrixWorld).invert();
  const mats = new Map();
  const buckets = new Map();
  const visit = (o) => {
    if (o !== root && skip(o)) return;
    for (const c of o.children) visit(c);
    if (!o.isMesh || !o.visible || Array.isArray(o.material)) return;
    const g = o.geometry.clone().applyMatrix4(new THREE.Matrix4().multiplyMatrices(inv, o.matrixWorld)).applyMatrix4(turn);
    if (!g.index) g.setIndex([...Array(g.attributes.position.count).keys()]);
    if (!mats.has(o.material.uuid)) {
      const c = o.material.clone();
      c.name = `${name}_m${mats.size}`;
      mats.set(o.material.uuid, c);
    }
    const mat = mats.get(o.material.uuid);
    const keep = ['position', 'normal', ...(mat.map || mat.emissiveMap ? ['uv'] : [])];
    for (const k of Object.keys(g.attributes)) if (!keep.includes(k)) g.deleteAttribute(k);
    if (!g.attributes.normal) g.computeVertexNormals();
    if (!buckets.has(mat)) buckets.set(mat, []);
    buckets.get(mat).push(g);
  };
  visit(root);
  let i = 0;
  for (const [mat, list] of buckets) {
    const mesh = new THREE.Mesh(list.length > 1 ? mergeGeometries(list, false) : list[0], mat);
    mesh.name = `${name}_part${i++}`;
    out.add(mesh);
  }
  return out;
}

async function save(group, name) {
  const buf = await new GLTFExporter().parseAsync(group, { binary: true });
  await fetch(`http://127.0.0.1:4399/${name}.glb`, { method: 'POST', headers: { 'content-type': 'application/octet-stream' }, body: buf });
  return { name, meshes: group.children.length, bytes: buf.byteLength };
}

const layouts = {};
const saved = [];
for (const def of FLEET) {
  const { model } = buildModel(def);
  const v = { def, model, eye: new THREE.Vector3(...def.eye) };
  const ck = new Cockpit(v);
  if (!ck.screens.length && !ck.rigs.length) continue;
  model.updateMatrixWorld(true);
  const id = def.id;
  const screens = new Set(ck.screens.map((s) => s.mesh));
  const rigged = new Map(ck.rigs.map((r, k) => [r.node, k]));
  const inv = new THREE.Matrix4().copy(model.matrixWorld).invert();
  const relTo = (base, o) => new THREE.Matrix4().multiplyMatrices(new THREE.Matrix4().copy(base.matrixWorld).invert(), o.matrixWorld);

  // (The cockpit's group sits at the model's origin, so its frame is the model's.)
  saved.push(await save(flatten(ck.group, `cockpit_${id}`, (o) => screens.has(o) || rigged.has(o)), `cockpit_${id}`));
  const parts = [];
  for (const [k, r] of ck.rigs.entries()) {
    // The nearest moving part it rides on, if any.
    let p = r.node.parent;
    while (p && !rigged.has(p) && p !== model) p = p.parent;
    const parent = p && rigged.has(p) ? rigged.get(p) : -1;
    const name = `cockpit_${id}_p${k}`;
    saved.push(await save(flatten(r.node, name, (o) => screens.has(o) || rigged.has(o)), name));
    parts.push({ mesh: name, parent, m: round(parent < 0 ? new THREE.Matrix4().multiplyMatrices(inv, r.node.matrixWorld) : relTo(p, r.node)), axis: r.axis, signal: r.signal, gain: +r.gain.toFixed(6) });
  }
  layouts[id] = {
    eye: ck.eye ?? def.eye,
    pitch: ck.pitch,
    scope: !!ck.needsScope,
    chart: !!ck.needsChart,
    screens: ck.screens.map((s) => ({
      face: s.face,
      w: s.mesh.geometry.parameters.width,
      h: s.mesh.geometry.parameters.height,
      px: s.W,
      hz: s.hz,
      lit: s.lit,
      glow: s.glow,
      m: round(new THREE.Matrix4().multiplyMatrices(inv, s.mesh.matrixWorld)),
    })),
    parts,
  };
}

await fetch('http://127.0.0.1:4399/cockpits.json', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(layouts, null, 1) });
export default { saved, boats: Object.keys(layouts) };
