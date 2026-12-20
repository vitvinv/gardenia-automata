/* Gardenia Automata — 3D plant view for an opened card.
   Loaded with a dynamic import() the first time a card opens (or on load for
   cards already in localStorage), so nothing WebGL downloads with the page.
   Draws the garden's own plant GLB (same file the AR scene uses) inside the
   card face: slow turntable + drag to turn, paused off-screen / in a hidden
   tab, still frame under prefers-reduced-motion. */
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

const mounted = new Map(); // host element -> promise

export function mount(host, url) {
  if (mounted.has(host)) return mounted.get(host);
  const p = create(host, url);
  mounted.set(host, p);
  return p;
}

async function create(host, url) {
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
  renderer.setClearColor(0x000000, 0);
  const canvas = renderer.domElement;
  canvas.setAttribute('aria-hidden', 'true');
  host.appendChild(canvas);

  const scene = new THREE.Scene();
  scene.add(new THREE.HemisphereLight(0xffffff, 0x444444, 2.2));
  const sun = new THREE.DirectionalLight(0xffffff, 2.0);
  sun.position.set(2.2, 3.0, 2.4);
  scene.add(sun);

  const camera = new THREE.PerspectiveCamera(30, 2 / 3, 0.01, 100);
  const gltf = await new GLTFLoader().loadAsync(url);

  const root = gltf.scene;
  const box = new THREE.Box3().setFromObject(root);
  const center = box.getCenter(new THREE.Vector3());
  const size = box.getSize(new THREE.Vector3());
  root.position.sub(center);

  const pivot = new THREE.Group();
  pivot.add(root);
  scene.add(pivot);

  // half extents: the turntable sweeps the plant around Y, so the worst-case
  // width is the diagonal of the XZ footprint; fit both faces of the frame
  const halfW = Math.hypot(size.x, size.z) / 2;
  const halfH = size.y / 2;
  // a slight three-quarter start angle instead of the flat front view
  pivot.rotation.y = -0.45;

  function fit() {
    const w = host.clientWidth || 200;
    const h = host.clientHeight || 300;
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    const vfov = THREE.MathUtils.degToRad(camera.fov);
    const hfov = 2 * Math.atan(Math.tan(vfov / 2) * camera.aspect);
    const dist = Math.max(halfH / Math.tan(vfov / 2), halfW / Math.tan(hfov / 2)) * 1.08;
    camera.position.set(0, 0, dist);
    camera.lookAt(0, 0, 0);
    camera.updateProjectionMatrix();
  }
  fit();
  if (window.ResizeObserver) new ResizeObserver(fit).observe(host);

  const reduce = !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
  let visible = true;
  let dragging = false;
  let lastX = 0;
  let moved = 0;
  const SPIN = 0.32; // rad/s

  if (window.IntersectionObserver) {
    new IntersectionObserver(function (entries) {
      visible = entries[0].isIntersecting;
    }, { threshold: 0.01 }).observe(host);
  }

  canvas.addEventListener('pointerdown', function (e) {
    dragging = true;
    moved = 0;
    lastX = e.clientX;
    try { canvas.setPointerCapture(e.pointerId); } catch (err) {}
  });
  canvas.addEventListener('pointermove', function (e) {
    if (!dragging) return;
    const dx = e.clientX - lastX;
    lastX = e.clientX;
    moved += Math.abs(dx);
    pivot.rotation.y += dx * 0.01;
  });
  const endDrag = function () { dragging = false; };
  canvas.addEventListener('pointerup', endDrag);
  canvas.addEventListener('pointercancel', endDrag);
  // a drag ends on the card link: swallow that click
  canvas.addEventListener('click', function (e) {
    if (moved > 6) {
      e.preventDefault();
      e.stopPropagation();
    }
    moved = 0;
  }, true);

  const clock = new THREE.Clock();
  let raf = 0;
  function loop() {
    raf = requestAnimationFrame(loop);
    const dt = Math.min(clock.getDelta(), 0.05);
    if (visible && !document.hidden) {
      if (!reduce && !dragging) pivot.rotation.y += SPIN * dt;
      renderer.render(scene, camera);
    }
  }
  renderer.render(scene, camera);
  loop();

  return {
    dispose: function () {
      cancelAnimationFrame(raf);
      renderer.dispose();
      canvas.remove();
    }
  };
}