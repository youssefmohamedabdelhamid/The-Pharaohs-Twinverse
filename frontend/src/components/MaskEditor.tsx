import { useEffect, useRef, useState } from "react";
import { blobUrl } from "../api";

// Brush/eraser editor for a binary crack mask at the photograph's full resolution.
// The result is uploaded as a NEW mask version; the parent version is never modified.
export default function MaskEditor({ imageUrl, maskUrl, onSave, busy }: {
  imageUrl: string; maskUrl: string; busy?: boolean; onSave: (png: Blob, note: string) => void;
}) {
  const base = useRef<HTMLCanvasElement>(null);
  const mask = useRef<HTMLCanvasElement>(null);
  const [tool, setTool] = useState<"brush" | "eraser">("eraser");
  const [size, setSize] = useState(10);
  const [note, setNote] = useState("");
  const [ready, setReady] = useState(false);
  const [dirty, setDirty] = useState(0);
  const drawing = useRef(false);
  const history = useRef<ImageData[]>([]);

  useEffect(() => {
    let urls: string[] = [];
    (async () => {
      const [iu, mu] = await Promise.all([blobUrl(imageUrl), blobUrl(maskUrl)]);
      urls = [iu, mu];
      const [img, m] = await Promise.all([load(iu), load(mu)]);
      for (const c of [base.current!, mask.current!]) { c.width = img.width; c.height = img.height; }
      base.current!.getContext("2d")!.drawImage(img, 0, 0);
      const mc = mask.current!.getContext("2d")!;
      const tmp = document.createElement("canvas");
      tmp.width = img.width; tmp.height = img.height;
      const tc = tmp.getContext("2d")!;
      tc.drawImage(m, 0, 0);
      const src = tc.getImageData(0, 0, img.width, img.height);
      const out = mc.createImageData(img.width, img.height);
      for (let i = 0; i < src.data.length; i += 4) {
        if (src.data[i] > 127) { out.data[i] = 255; out.data[i + 1] = 40; out.data[i + 2] = 60; out.data[i + 3] = 255; }
      }
      mc.putImageData(out, 0, 0);
      setReady(true);
    })();
    return () => urls.forEach((u) => URL.revokeObjectURL(u));
  }, [imageUrl, maskUrl]);

  const pos = (e: React.PointerEvent) => {
    const c = mask.current!, r = c.getBoundingClientRect();
    return [((e.clientX - r.left) / r.width) * c.width, ((e.clientY - r.top) / r.height) * c.height];
  };
  const paint = (e: React.PointerEvent) => {
    const ctx = mask.current!.getContext("2d")!;
    const [x, y] = pos(e);
    ctx.globalCompositeOperation = tool === "eraser" ? "destination-out" : "source-over";
    ctx.fillStyle = "rgba(255,40,60,1)";
    ctx.beginPath();
    ctx.arc(x, y, size / 2, 0, Math.PI * 2);
    ctx.fill();
  };
  const down = (e: React.PointerEvent) => {
    const c = mask.current!;
    history.current.push(c.getContext("2d")!.getImageData(0, 0, c.width, c.height));
    if (history.current.length > 20) history.current.shift();
    drawing.current = true;
    (e.target as Element).setPointerCapture(e.pointerId);
    paint(e);
  };
  const undo = () => {
    const prev = history.current.pop();
    if (prev) { mask.current!.getContext("2d")!.putImageData(prev, 0, 0); setDirty((d) => Math.max(0, d - 1)); }
  };
  const save = () => {
    const c = mask.current!;
    const src = c.getContext("2d")!.getImageData(0, 0, c.width, c.height);
    const out = document.createElement("canvas");
    out.width = c.width; out.height = c.height;
    const oc = out.getContext("2d")!;
    const d = oc.createImageData(c.width, c.height);
    for (let i = 0; i < src.data.length; i += 4) {
      const v = src.data[i + 3] > 127 ? 255 : 0;
      d.data[i] = d.data[i + 1] = d.data[i + 2] = v; d.data[i + 3] = 255;
    }
    oc.putImageData(d, 0, 0);
    out.toBlob((b) => b && onSave(b, note), "image/png");
  };
  return (
    <div className="editor">
      <div className="toolbar row">
        <button className={tool === "brush" ? "on" : ""} onClick={() => setTool("brush")}>Brush (add crack)</button>
        <button className={tool === "eraser" ? "on" : ""} onClick={() => setTool("eraser")}>Eraser (remove)</button>
        <label>Size <input type="range" min={2} max={40} value={size} onChange={(e) => setSize(+e.target.value)} /> {size}px</label>
        <button onClick={undo} disabled={!history.current.length}>Undo</button>
      </div>
      <div className="stack" aria-label="Mask editor canvas">
        <canvas ref={base} />
        <canvas ref={mask} className="maskc" onPointerDown={down}
          onPointerMove={(e) => drawing.current && paint(e)}
          onPointerUp={() => { drawing.current = false; setDirty((d) => d + 1); }} />
        {!ready ? <div className="ph muted">loading…</div> : null}
      </div>
      <div className="row">
        <input className="grow" placeholder="Edit note (what you changed and why)" value={note}
          onChange={(e) => setNote(e.target.value)} />
        <button className="primary" disabled={!ready || busy || !dirty} onClick={save}>Save as new version</button>
      </div>
    </div>
  );
}

function load(src: string): Promise<HTMLImageElement> {
  return new Promise((res, rej) => { const i = new Image(); i.onload = () => res(i); i.onerror = rej; i.src = src; });
}
