// Run in the browser sim's page (npm run dev, with Tools/export/receive.mjs
// listening) to save every boat and buoy as a .glb with its paint:
// paste into the console. Each model is turned so that in Unreal it faces +X.
// The same copy of three.js the sim's own modules load.
const src = await (await fetch('/src/vessels/vessel.js')).text();
const THREE = await import(/from\s+"([^"]*three\.js[^"]*)"/.exec(src)[1]);
const { GLTFExporter } = await import('/node_modules/three/examples/jsm/exporters/GLTFExporter.js');
const { mergeGeometries } = await import('/node_modules/three/examples/jsm/utils/BufferGeometryUtils.js');
const { FLEET } = await import('/src/vessels/fleet.js');
const { buildModel } = await import('/src/vessels/vessel.js');
const { Buoys } = await import('/src/buoys.js');

/** The model as one flat list of meshes, instances baked into one. */
function flatten(root, name) {
  const out = new THREE.Group();
  out.name = name;
  const turn = new THREE.Matrix4().makeRotationY(-Math.PI / 2);
  const mats = new Map();
  const named = (m, vertexColors) => {
    const key = m.uuid + vertexColors;
    if (!mats.has(key)) {
      const c = m.clone();
      c.name = `${name}_m${mats.size}`;
      if (vertexColors) c.vertexColors = true;
      mats.set(key, c);
    }
    return mats.get(key);
  };
  const buckets = new Map(); // material -> geometries
  root.updateMatrixWorld(true);
  root.traverse((o) => {
    if (!o.isMesh || !o.visible || Array.isArray(o.material)) return;
    const copies = [];
    if (o.isInstancedMesh) {
      const m = new THREE.Matrix4();
      const col = new THREE.Color(1, 1, 1);
      for (let i = 0; i < o.count; i++) {
        o.getMatrixAt(i, m);
        if (o.instanceColor) o.getColorAt(i, col);
        const g = o.geometry.clone().applyMatrix4(new THREE.Matrix4().multiplyMatrices(o.matrixWorld, m));
        if (o.instanceColor) {
          const n = g.attributes.position.count;
          const a = new Float32Array(n * 3);
          for (let k = 0; k < n; k++) a.set([col.r, col.g, col.b], k * 3);
          g.setAttribute('color', new THREE.BufferAttribute(a, 3));
        }
        copies.push(g);
      }
    } else copies.push(o.geometry.clone().applyMatrix4(o.matrixWorld));
    for (let g of copies) {
      g.applyMatrix4(turn);
      if (!g.index) {
        const n = g.attributes.position.count;
        g.setIndex([...Array(n).keys()]);
      }
      const mat = named(o.material, !!g.attributes.color && (o.material.vertexColors || o.isInstancedMesh));
      const keep = ['position', 'normal', ...(mat.map || mat.emissiveMap ? ['uv'] : []), ...(mat.vertexColors ? ['color'] : [])];
      for (const k of Object.keys(g.attributes)) if (!keep.includes(k)) g.deleteAttribute(k);
      if (!g.attributes.normal) g.computeVertexNormals();
      if (keep.includes('uv') && !g.attributes.uv) g.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(g.attributes.position.count * 2), 2));
      if (!buckets.has(mat)) buckets.set(mat, []);
      buckets.get(mat).push(g);
    }
  });
  let i = 0;
  for (const [mat, list] of buckets) {
    const g = list.length > 1 ? mergeGeometries(list, false) : list[0];
    const mesh = new THREE.Mesh(g, mat);
    mesh.name = `${name}_part${i++}`;
    out.add(mesh);
  }
  return out;
}

async function save(group, name) {
  const buf = await new GLTFExporter().parseAsync(group, { binary: true });
  await fetch(`http://127.0.0.1:4399/${name}.glb`, { method: 'POST', headers: { 'content-type': 'application/octet-stream' }, body: buf });
  const box = new THREE.Box3().setFromObject(group);
  const r = (v) => [v.x, v.y, v.z].map((x) => +x.toFixed(2));
  return { name, meshes: group.children.length, bytes: buf.byteLength, min: r(box.min), max: r(box.max) };
}

const done = [];
for (const def of FLEET) done.push(await save(flatten(buildModel(def).model, `boat_${def.id}`), `boat_${def.id}`));
const buoys = new Buoys(new THREE.Scene(), null, ['red', 'green', 'safe'].map((type) => ({ type, x: 0, z: 0 })));
for (const [i, type] of ['red', 'green', 'safe'].entries()) done.push(await save(flatten(buoys.items[i].mesh, `buoy_${type}`), `buoy_${type}`));
done;
