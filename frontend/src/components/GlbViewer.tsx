import { useEffect, useRef, useState } from "react";
import * as THREE from "three";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { arrayBuffer } from "../api";
import { addLights, frameFront, limitOrbit, prepareTwin } from "./twinScene";

// Shows the documentation twin; the crack layer is a separate node that can be toggled.
export default function GlbViewer({ url, label }: { url: string; label?: string }) {
  const host = useRef<HTMLDivElement>(null);
  const reset = useRef<() => void>(() => {});
  const [layer, setLayer] = useState<THREE.Object3D | null>(null);
  const [showLayer, setShowLayer] = useState(true);
  const [err, setErr] = useState<string>();
  const [credit, setCredit] = useState<string>();
  useEffect(() => {
    const el = host.current!;
    const w = el.clientWidth || 600, h = 460;
    const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
    renderer.setSize(w, h);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    el.appendChild(renderer.domElement);
    const scene = new THREE.Scene();
    scene.background = new THREE.Color("#0b1422");
    const cam = new THREE.PerspectiveCamera(35, w / h, 0.01, 100);
    addLights(scene);
    const controls = new OrbitControls(cam, renderer.domElement);
    controls.enableDamping = true;
    controls.enablePan = false;
    reset.current = () => controls.reset();
    let stop = false;
    arrayBuffer(url).then((buf) => new GLTFLoader().parse(buf, "", (g) => {
      const root = g.scene;
      setCredit((g.asset as { copyright?: string }).copyright);
      limitOrbit(controls, prepareTwin(root));
      scene.add(root);
      frameFront(root, cam, controls);
      let found: THREE.Object3D | null = null;
      root.traverse((o) => { if (/crack/i.test(o.name)) found = found || o; });
      setLayer(found);
    }, (e) => setErr(String(e)))).catch((e) => setErr(String(e)));
    const onResize = () => {
      const nw = el.clientWidth || w;
      renderer.setSize(nw, h);
      cam.aspect = nw / h;
      cam.updateProjectionMatrix();
    };
    window.addEventListener("resize", onResize);
    const loop = () => { if (stop) return; controls.update(); renderer.render(scene, cam); requestAnimationFrame(loop); };
    loop();
    return () => { stop = true; window.removeEventListener("resize", onResize); controls.dispose(); renderer.dispose(); el.innerHTML = ""; };
  }, [url]);
  useEffect(() => { if (layer) layer.visible = showLayer; }, [layer, showLayer]);
  return (
    <div className="viewer">
      <div ref={host} className="viewer-canvas" />
      <div className="row between small">
        <span className="muted">{label || "Actual-state twin"} · drag to rotate, scroll to zoom</span>
        <span className="row">
          <button type="button" onClick={() => reset.current()}>Reset view</button>
          {layer ? (
            <label><input type="checkbox" checked={showLayer} onChange={(e) => setShowLayer(e.target.checked)} /> crack
              layer (separate node)</label>
          ) : <span className="muted">no crack layer in this model</span>}
        </span>
      </div>
      {credit ? <div className="muted small">3D model: {credit}</div> : null}
      {err ? <div className="problem">Viewer error: {err}</div> : null}
    </div>
  );
}
