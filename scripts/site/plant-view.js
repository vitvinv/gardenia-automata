/* Gardenia Automata — 3D plant view for the plant page (one day of the week).
   Loaded with a dynamic import('/plant-view.js') only on plant.html, so the
   cards page downloads no WebGL code.

   Shows the plant's stage for the day the visitor came (Monday = stage 1
   sprout ... Sunday = stage 7 full bloom): a still frame, not an animation.
   The stages are the AR app's own files (scripts/plant_stages.py), so the page
   always matches the sticker.
   The canvas is transparent: the backdrop is the .grow3d__stage element
   (CSS --stage-bg). Every
   stage is framed against the full-bloom stage, so the flower sits low and
   small on Monday and fills the frame on Sunday. */
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

export function mount(host, opts) {
  const urls = opts.stages || [];
  if (!urls.length) return Promise.resolve(null);
  const day = Math.max(0, Math.min(urls.length - 1, opts.day || 0));
  const last = urls.length - 1;

  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
  renderer.setClearColor(0x000000, 0);
  const canvas = renderer.domElement;
  canvas.setAttribute('aria-hidden', 'true');
  host.appendChild(canvas);

  const scene = new THREE.Scene();
  scene.add(new THREE.HemisphereLight(0xffffff, 0x555555, 2.2));
  const sun = new THREE.DirectionalLight(0xffffff, 2.0);
  sun.position.set(2.2, 3.0, 2.4);
  scene.add(sun);

  const camera = new THREE.PerspectiveCamera(26, 4 / 5, 0.01, 100);
  const loader = new GLTFLoader();

  // today's stage + the full-bloom stage (used only to frame the whole week)
  const wanted = day === last ? [urls[day]] : [urls[day], urls[last]];
  // radians; a clump that faces the viewer sets its own in plants.json
  const START_ROT = opts.turn === undefined ? -0.45 : opts.turn;

  function group(gltf) {
    gltf.scene.traverse(function (o) {
      if (!o.isMesh) return;
      const mats = Array.isArray(o.material) ? o.material : [o.material];
      mats.forEach(function (m) { m.roughness = 0.85; });
    });
    const g = new THREE.Group();
    g.add(gltf.scene);
    g.rotation.y = START_ROT;
    g.updateMatrixWorld(true);
    return g;
  }

  return Promise.all(wanted.map(function (u) { return loader.loadAsync(u); })).then(function (gltfs) {
    const shown = group(gltfs[0]);
    const full = gltfs.length > 1 ? group(gltfs[1]) : shown;

    // frame on the full-bloom silhouette (rotated AABB): the sprout stays a
    // small figure at the bottom of the same frame instead of being zoomed up
    const box = new THREE.Box3().setFromObject(full);
    if (full !== shown) box.union(new THREE.Box3().setFromObject(shown));
    const size = box.getSize(new THREE.Vector3());
    const center = box.getCenter(new THREE.Vector3());
    // the points themselves: what stands closer to the camera than the centre
    // looks bigger and would run out of a frame made for the box alone
    const points = [];
    full.traverse(function (o) {
      if (!o.isMesh) return;
      const position = o.geometry.attributes.position;
      for (let i = 0; i < position.count; i++) {
        points.push(new THREE.Vector3().fromBufferAttribute(position, i).applyMatrix4(o.matrixWorld).sub(center));
      }
    });
    shown.position.sub(center);

    const halfW = size.x / 2;
    const halfH = size.y / 2;

    scene.add(shown);

    function fit() {
      const w = host.clientWidth || 300;
      const h = host.clientHeight || 375;
      renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
      renderer.setSize(w, h, false);
      camera.aspect = w / h;
      const vfov = THREE.MathUtils.degToRad(camera.fov);
      const hfov = 2 * Math.atan(Math.tan(vfov / 2) * camera.aspect);
      const tanV = Math.tan(vfov / 2), tanH = Math.tan(hfov / 2);
      let dist = Math.max(halfH / tanV, halfW / tanH) * 1.08;
      points.forEach(function (p) {
        dist = Math.max(dist, p.z + Math.max(Math.abs(p.y) / tanV, Math.abs(p.x) / tanH) * 1.05);
      });
      camera.position.set(0, 0, dist);
      camera.lookAt(0, 0, 0);
      camera.updateProjectionMatrix();
      renderer.render(scene, camera);
    }
    fit();
    if (window.ResizeObserver) new ResizeObserver(fit).observe(host);

    return {
      day: day,
      render: fit,
      dispose: function () { renderer.dispose(); canvas.remove(); }
    };
  });
}
