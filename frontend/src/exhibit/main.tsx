import { StrictMode, useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import * as THREE from "three";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import "./exhibit.css";

type Pack = { title: Record<string, string>; story: Record<string, string>; answers: any[];
  fallback_answer: Record<string, string>; accession_number: string; mapping_outcome?: string;
  restoration?: { label: string; candidate_id: string } };

// Answer bank matching: a question is answered only from the GP-approved pack; otherwise refuse.
export function answer(pack: Pack, q: string, lang: "en" | "ar"): { text: string; matched: string | null } {
  const norm = (s: string) => s.toLowerCase().replace(/[^\p{L}\p{N}\s]/gu, " ").replace(/\s+/g, " ").trim();
  const nq = norm(q);
  let best: any = null, bestScore = 0;
  for (const a of pack.answers) {
    for (const k of [...a.q_en, ...a.q_ar]) {
      const nk = norm(k);
      if (!nk) continue;
      let score = nq.includes(nk) ? 1 : 0;
      if (!score) {
        const kt = nk.split(" "), qt = new Set(nq.split(" "));
        score = kt.filter((t) => qt.has(t)).length / kt.length;
      }
      if (score > bestScore) { bestScore = score; best = a; }
    }
  }
  if (best && bestScore >= 0.6) return { text: lang === "ar" ? best.a_ar : best.a_en, matched: best.id };
  return { text: pack.fallback_answer[lang], matched: null };
}

function Stage({ onFail }: { onFail: () => void }) {
  const host = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = host.current!;
    const w = el.clientWidth, h = el.clientHeight;
    const r = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    r.setSize(w, h);
    el.appendChild(r.domElement);
    const scene = new THREE.Scene();
    const cam = new THREE.PerspectiveCamera(30, w / h, 0.01, 100);
    scene.add(new THREE.AmbientLight(0x88bbff, 1.2));
    const key = new THREE.DirectionalLight(0xffffff, 1.6); key.position.set(1, 1, 2); scene.add(key);
    let model: THREE.Object3D | null = null, stop = false;
    const tryLoad = (name: string) => new Promise<THREE.Object3D>((res, rej) =>
      new GLTFLoader().load(`/pkg/${name}`, (g) => res(g.scene), undefined, rej));
    tryLoad("twin_with_crack_layer.glb").catch(() => tryLoad("twin.glb")).then((m) => {
      model = m;
      m.traverse((o: any) => {
        if (o.isMesh && /crack/i.test(o.name)) o.material = new THREE.MeshBasicMaterial({ color: 0x38e8ff });
      });
      const box = new THREE.Box3().setFromObject(m), c = box.getCenter(new THREE.Vector3());
      const s = box.getSize(new THREE.Vector3()).length();
      m.position.sub(c);
      cam.position.set(0, 0, s * 1.25);
      scene.add(m);
    }).catch(onFail);
    const loop = () => { if (stop) return; if (model) model.rotation.y = Math.sin(performance.now() / 3000) * 0.6;
      r.render(scene, cam); requestAnimationFrame(loop); };
    loop();
    return () => { stop = true; r.dispose(); el.innerHTML = ""; };
  }, [onFail]);
  return <div className="stage" ref={host} />;
}

function App() {
  const [status, setStatus] = useState<any>(null);
  const [pack, setPack] = useState<Pack | null>(null);
  const [lang, setLang] = useState<"en" | "ar">("en");
  const [no3d, setNo3d] = useState(false);
  const [q, setQ] = useState("");
  const [reply, setReply] = useState<{ text: string; matched: string | null } | null>(null);
  useEffect(() => {
    const load = () => fetch("/api/status").then((r) => r.json()).then((s) => {
      setStatus(s);
      if (s.verified) fetch("/pkg/visitor_pack.json").then((r) => r.json()).then(setPack);
    });
    load();
    const t = setInterval(load, 15000);
    return () => clearInterval(t);
  }, []);
  if (!status) return <div className="closed">…</div>;
  const level = status.level === "L0" && no3d ? "L1" : status.level;
  if (level === "L3" || !pack) return (
    <div className="closed"><h1>Exhibit temporarily unavailable</h1><h2 dir="rtl">المعرض غير متاح مؤقتًا</h2>
      <p>No verified exhibit package is available (L3 fallback). {status.candidate_status ? `Last check: ${status.candidate_status}.` : ""}</p>
      <div className="sim">Hologram screen simulation · no hologram hardware is integrated</div></div>);
  const has = (n: string) => (status.files || []).includes(n);
  const suggestions = pack.answers.map((a) => (lang === "ar" ? a.q_ar[0] : a.q_en[0]));
  return (
    <div className={`exhibit ${lang}`} dir={lang === "ar" ? "rtl" : "ltr"}>
      <header>
        <div><h1>{pack.title[lang]}</h1><small>{pack.accession_number}</small></div>
        <div className="controls">
          <button onClick={() => setLang(lang === "en" ? "ar" : "en")}>{lang === "en" ? "العربية" : "English"}</button>
          <span className={`lvl ${level}`}>{level}</span>
        </div>
      </header>
      {level === "L0" ? <Stage onFail={() => setNo3d(true)} /> :
        <div className="stage flat"><p>{lang === "ar" ? "العرض ثلاثي الأبعاد غير متاح" : "3D view unavailable (fallback)"}</p></div>}
      <section className="story"><p>{pack.story[lang]}</p>
        {level !== "L2" && has(`narration_${lang}.wav`) ? <audio controls src={`/pkg/narration_${lang}.wav`} /> : null}</section>
      {pack.restoration && has("restoration_hypothesis.png") ? (
        <section className="hypothesis">
          <div className="hyp-frame"><img src="/pkg/restoration_hypothesis.png" alt="virtual restoration hypothesis" />
            <span className="hyp-label">{lang === "ar" ? "فرضية · ليست دليلًا" : "HYPOTHESIS · not evidence"}</span></div>
          <p>{lang === "ar" ? "ترميم افتراضي معتمد من أخصائي ترميم؛ لا يمثل المظهر الأصلي المؤكد للقطعة."
            : "Virtual restoration approved by a conservator as a hypothesis. It does not show the object's confirmed original appearance."}</p>
        </section>) : null}
      <section className="ask">
        <form onSubmit={(e) => { e.preventDefault(); setReply(answer(pack, q, lang)); }}>
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder={lang === "ar" ? "اسأل عن هذا التمثال" : "Ask about this statue"} />
          <button>{lang === "ar" ? "اسأل" : "Ask"}</button>
        </form>
        <div className="chips">{suggestions.map((s) => <button key={s} onClick={() => { setQ(s); setReply(answer(pack, s, lang)); }}>{s}</button>)}</div>
        {reply ? <div className={`reply ${reply.matched ? "" : "refuse"}`}>{reply.text}</div> : null}
      </section>
      <footer className="sim">Hologram screen simulation · no hologram hardware is integrated · signed package {status.package_id?.slice(0, 8)} verified offline</footer>
    </div>
  );
}

const el = document.getElementById("root");
if (el) createRoot(el).render(<StrictMode><App /></StrictMode>);
