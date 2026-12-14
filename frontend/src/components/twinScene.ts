import * as THREE from "three";
import type { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";

// Display-only helpers shared by the staff twin viewer and the offline exhibit.
// They change how a model is shown (texture orientation, centring, camera, lights),
// never the stored model, its geometry or the crack layer node.

// The demonstration relief proxies (node "actual_state_twin", written by
// tools/fixtures/prepare_demo_assets.py with trimesh) have upright geometry, but their
// texture V coordinate is inverted, so the photograph appears upside down on the statue.
// Flipping the texture transform at display time fixes this without touching the pinned
// fixture files; the crack layer is geometry (no texture), so its alignment is unchanged.
const FIXTURE_PROXY = /^actual_state_twin/;

// Returns true for a 2.5D relief proxy (open at the back), false for a full scan.
export function prepareTwin(root: THREE.Object3D): boolean {
  let relief = false;
  root.traverse((o) => {
    const mesh = o as THREE.Mesh;
    if (!mesh.isMesh || !FIXTURE_PROXY.test(mesh.name)) return;
    relief = true;
    for (const m of ([] as THREE.Material[]).concat(mesh.material)) {
      const map = (m as THREE.MeshStandardMaterial).map;
      if (map && !map.userData.vFlipped) {
        map.userData.vFlipped = true;
        map.center.set(0.5, 0.5);
        map.repeat.set(1, -1);
        map.needsUpdate = true;
      }
      m.side = THREE.DoubleSide; // the relief is open at the back
    }
  });
  // Centre the whole model (statue and crack layer together) on the origin.
  const box = new THREE.Box3().setFromObject(root);
  root.position.sub(box.getCenter(new THREE.Vector3()));
  return relief;
}

// A relief proxy has no back, so orbiting is limited to the front half; a full scan turns 360 degrees.
export function limitOrbit(controls: OrbitControls, relief: boolean): void {
  controls.minAzimuthAngle = relief ? -0.9 : -Infinity;
  controls.maxAzimuthAngle = relief ? 0.9 : Infinity;
  controls.minPolarAngle = 0.15;
  controls.maxPolarAngle = Math.PI - 0.15;
}

export function addLights(scene: THREE.Scene): void {
  scene.add(new THREE.HemisphereLight(0xfff4e0, 0x2a3442, 1.1));
  const key = new THREE.DirectionalLight(0xffffff, 1.6);
  key.position.set(1.2, 1.6, 2.4);
  const fill = new THREE.DirectionalLight(0xdfe8ff, 0.6);
  fill.position.set(-2, 0.4, 1.5);
  const rim = new THREE.DirectionalLight(0xffffff, 0.5);
  rim.position.set(0, 1.5, -2);
  scene.add(key, fill, rim);
}

// Places the camera in front of the statue (+Z, Y up) so that it fills about 85 % of the view.
export function frameFront(root: THREE.Object3D, cam: THREE.PerspectiveCamera, controls?: OrbitControls, fill = 0.85) {
  const size = new THREE.Box3().setFromObject(root).getSize(new THREE.Vector3());
  const t = Math.tan(THREE.MathUtils.degToRad(cam.fov / 2));
  const dist = Math.max(size.y / 2 / t, size.x / 2 / (t * cam.aspect)) / fill + size.z / 2;
  cam.position.set(0, size.y * 0.04, dist);
  cam.near = dist / 100;
  cam.far = dist * 100;
  cam.updateProjectionMatrix();
  if (controls) {
    controls.target.set(0, 0, 0);
    controls.minDistance = dist * 0.3;
    controls.maxDistance = dist * 3;
    controls.update();
    controls.saveState();
  } else {
    cam.lookAt(0, 0, 0);
  }
}
