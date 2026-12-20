/* Gardenia Automata — 3D plant view for the plant page (one day of the week).
   Loaded with a dynamic import('/plant-view.js') only on plant.html, so the
   cards page downloads no WebGL code.

   Shows the plant's stage for the day the visitor came (Monday = stage 1
   sprout ... Sunday = stage 7 full bloom): a still frame, not an animation.
   The stages come from scripts/plant_stages.py (the garden's own species and
   seed, same plants the AR scene uses); for a garden whose AR file holds
   several plants (black-eyed Susan) the AR node transforms are re-applied so
   the page matches the sticker.
   The canvas is transparent: the backdrop is the .grow3d__stage element
   (CSS --stage-bg), so it follows the light / dark theme by itself. Every
   stage is framed against the full-bloom stage, so the flower sits low and
   small on Monday and fills the frame on Sunday. */
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

export function mount(host, opts) {
  const urls = opts.stages || [];
  if (!urls.length) return Promise.resolve(null);
  const instances = opts.instances && opts.instances.length ? opts.instances : null;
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
  const START_ROT = -0.45;

  function group(gltf) {
    gltf.scene.traverse(function (o) {
      if (!o.isMesh) return;
      const mats = Array.isArray(o.material) ? o.material : [o.material];
      // stage GLBs ship without a material: undo the glTF default (metalness
      // 1) and keep the palette visible from both sides
      mats.forEach(function (m) { m.metalness = 0; m.roughness = 0.85; m.side = THREE.DoubleSide; });
    });
    const g = new THREE.Group();
    if (instances) {
      instances.forEach(function (inst, i) {
        const node = i === 0 ? gltf.scene : gltf.scene.clone(true);
        if (inst.t) node.position.fromArray(inst.t);
        if (inst.s) node.scale.fromArray(inst.s);
        if (inst.r) node.quaternion.fromArray(inst.r);
        g.add(node);
      });
    } else {
      g.add(gltf.scene);
    }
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
      const dist = Math.max(halfH / Math.tan(vfov / 2), halfW / Math.tan(hfov / 2)) * 1.08;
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
