import { useEffect, useRef, useState } from "react";
import * as THREE from "three";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { arrayBuffer } from "../api";

// Shows the documentation twin; the crack layer is a separate node that can be toggled.
export default function GlbViewer({ url, label }: { url: string; label?: string }) {
  const host = useRef<HTMLDivElement>(null);
  const [layer, setLayer] = useState<THREE.Object3D | null>(null);
  const [showLayer, setShowLayer] = useState(true);
  const [err, setErr] = useState<string>();
  useEffect(() => {
    const el = host.current!;
    const w = el.clientWidth || 600, h = 420;
    const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
    renderer.setSize(w, h);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    el.appendChild(renderer.domElement);
    const scene = new THREE.Scene();
    scene.background = new THREE.Color("#0b1422");
    const cam = new THREE.PerspectiveCamera(35, w / h, 0.01, 100);
    scene.add(new THREE.HemisphereLight(0xffffff, 0x334455, 1.6));
    const d = new THREE.DirectionalLight(0xffffff, 1.4);
    d.position.set(1, 2, 3);
    scene.add(d);
    const controls = new OrbitControls(cam, renderer.domElement);
    let stop = false;
    arrayBuffer(url).then((buf) => new GLTFLoader().parse(buf, "", (g) => {
      const root = g.scene;
      scene.add(root);
      const box = new THREE.Box3().setFromObject(root);
      const c = box.getCenter(new THREE.Vector3()), s = box.getSize(new THREE.Vector3()).length();
      cam.position.copy(c.clone().add(new THREE.Vector3(0, 0, s * 1.1)));
      controls.target.copy(c);
      let found: THREE.Object3D | null = null;
      root.traverse((o) => { if (/crack/i.test(o.name)) found = found || o; });
      setLayer(found);
    }, (e) => setErr(String(e)))).catch((e) => setErr(String(e)));
    const loop = () => { if (stop) return; controls.update(); renderer.render(scene, cam); requestAnimationFrame(loop); };
    loop();
    return () => { stop = true; renderer.dispose(); el.innerHTML = ""; };
  }, [url]);
  useEffect(() => { if (layer) layer.visible = showLayer; }, [layer, showLayer]);
  return (
    <div className="viewer">
      <div ref={host} className="viewer-canvas" />
      <div className="row between small">
        <span className="muted">{label || "Drag to orbit · scroll to zoom"}</span>
        {layer ? (
          <label><input type="checkbox" checked={showLayer} onChange={(e) => setShowLayer(e.target.checked)} /> crack
            layer (separate node)</label>
        ) : <span className="muted">no crack layer in this model</span>}
      </div>
      {err ? <div className="problem">Viewer error: {err}</div> : null}
    </div>
  );
}
