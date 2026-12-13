import { useEffect, useState } from "react";
import { blobUrl } from "../api";

// Before/after slider. "HYPOTHESIS" is a display overlay only; the stored candidate is unmodified.
export default function CompareSlider({ before, after }: { before: string; after: string }) {
  const [a, setA] = useState<string>();
  const [b, setB] = useState<string>();
  const [x, setX] = useState(50);
  useEffect(() => {
    let urls: string[] = [];
    Promise.all([blobUrl(before), blobUrl(after)]).then(([u1, u2]) => { urls = [u1, u2]; setA(u1); setB(u2); });
    return () => urls.forEach((u) => URL.revokeObjectURL(u));
  }, [before, after]);
  if (!a || !b) return <div className="ph muted">loading…</div>;
  return (
    <div className="compare">
      <img src={a} alt="original photograph" />
      <div className="after" style={{ clipPath: `inset(0 0 0 ${x}%)` }}>
        <img src={b} alt="restoration candidate (hypothesis)" />
        <div className="hyp-overlay">HYPOTHESIS · not evidence</div>
      </div>
      <input type="range" min={0} max={100} value={x} onChange={(e) => setX(+e.target.value)}
        aria-label="Compare original and candidate" />
      <div className="row between small muted"><span>Original</span><span>Candidate</span></div>
    </div>
  );
}
