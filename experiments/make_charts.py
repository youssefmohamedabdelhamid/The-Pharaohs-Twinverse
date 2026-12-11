"""Draw the QAS charts from the raw result files. Thresholds are the Milestone 2 values, unchanged."""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).parent
OUT = HERE / "charts"
OUT.mkdir(exist_ok=True)
NAVY, GOLD, GREY, RED, GREEN = "#1f2a44", "#c9a227", "#8a8f99", "#b03a2e", "#2e7d4f"
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 150})


def load(p):
    return json.loads((HERE / p).read_text(encoding="utf-8"))


def save(fig, name):
    fig.tight_layout()
    fig.savefig(OUT / name, bbox_inches="tight")
    plt.close(fig)
    print("wrote", OUT / name)


def qas1():
    runs = [("after_td11_2_analysis_workers", 2), ("scaled_5_analysis_workers", 5), ("scaled_10_analysis_workers", 10)]
    # A run is only charted if every analysis job completed; a run that failed for environmental reasons
    # (e.g. the host ran out of memory) is reported in the text, not drawn as a performance result.
    runs = [(r, n) for r, n in runs
            if (HERE / f"qas1_performance/results/{r}/summary.json").exists()
            and load(f"qas1_performance/results/{r}/summary.json")["completed"] == load(f"qas1_performance/results/{r}/summary.json")["analysis_jobs"]]
    # 1) result-time distribution per configuration
    fig, ax = plt.subplots(figsize=(7, 3.6))
    data = [[j["result_s"] for j in load(f"qas1_performance/results/{r}/analysis_jobs.json") if j.get("result_s")]
            for r, _ in runs]
    ax.boxplot(data, tick_labels=[f"{n} analysis workers" for _, n in runs], patch_artist=True,
               boxprops={"facecolor": "#e8ecf4", "color": NAVY}, medianprops={"color": GOLD, "linewidth": 2})
    ax.axhline(8, color=RED, ls="--", lw=1.2, label="M1 threshold: p95 ≤ 8 s")
    ax.set_ylabel("Time to crack-analysis result (s)")
    ax.set_title("QAS-1: 10 concurrent users × 3 rounds (simulated 4 s inference)")
    ax.legend(frameon=False, loc="upper right")
    save(fig, "qas1_result_time_by_workers.png")
    # 2) sensitivity curve p95 vs workers
    summ = [load(f"qas1_performance/results/{r}/summary.json") for r, _ in runs]
    fig, ax = plt.subplots(figsize=(6, 3.4))
    xs = [n for _, n in runs]
    ax.plot(xs, [s["M1_result_p95_s"] for s in summ], "o-", color=NAVY, label="result p95")
    ax.plot(xs, [s["worker_first_progress_p95_s"] for s in summ], "s--", color=GREY, label="queue wait to first worker progress, p95")
    ax.axhline(8, color=RED, ls="--", lw=1.2, label="M1 threshold 8 s")
    for x, s in zip(xs, summ):
        ax.annotate(f"{s['M1_result_p95_s']:.2f} s", (x, s["M1_result_p95_s"]), textcoords="offset points", xytext=(6, 6))
    ax.set_xticks(xs)
    ax.set_xlabel("Analysis worker replicas")
    ax.set_ylabel("Seconds")
    ax.set_title("Sensitivity point: worker pool size vs. result latency")
    ax.set_ylim(0, 25)
    ax.legend(frameon=False, fontsize=8)
    save(fig, "qas1_sensitivity_workers.png")
    # 3) first SSE event and browse latency (baseline)
    b = "after_td11_2_analysis_workers"
    fe = [j["first_event_s"] for j in load(f"qas1_performance/results/{b}/analysis_jobs.json") if j.get("first_event_s")]
    br = [r["latency_s"] for r in load(f"qas1_performance/results/{b}/browse_requests.json")]
    fig, axs = plt.subplots(1, 2, figsize=(8, 3.2))
    axs[0].hist(fe, bins=15, color=NAVY)
    axs[0].axvline(1, color=RED, ls="--", label="M2 threshold 1 s")
    axs[0].set_title("First progress event (SSE)")
    axs[0].set_xlabel("s")
    axs[0].legend(frameon=False)
    axs[1].hist(br, bins=30, color=GOLD)
    axs[1].set_title(f"Browse/review requests (n={len(br)})")
    axs[1].set_xlabel("s")
    save(fig, "qas1_first_event_and_browse.png")


def qas2():
    p = HERE / "qas2_recovery/results/trials.json"
    if not p.exists():
        print("QAS-2 results missing")
        return
    t = json.loads(p.read_text(encoding="utf-8"))
    n = [r["trial"] for r in t]
    fig, ax = plt.subplots(figsize=(7.5, 4.0))
    ax.bar([x - 0.2 for x in n], [r["detected_s"] or 0 for r in t], 0.4, color=GREY, label="detection (kill → RETRYING)")
    ax.bar([x + 0.2 for x in n], [r["recovered_s"] or 0 for r in t], 0.4, color=NAVY, label="recovery (kill → COMPLETED)")
    ax.axhline(30, color=GOLD, ls="--", lw=1.2, label="detection threshold 30 s")
    ax.axhline(60, color=RED, ls="--", lw=1.2, label="recovery threshold 60 s")
    ax.set_xticks(n)
    ax.set_xlabel("Trial (worker SIGKILL during a running analysis job)")
    ax.set_ylabel("Seconds")
    ax.set_title("QAS-2: 20 crash-injection trials")
    ax.legend(frameon=False, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.16), ncol=2)
    ax.set_ylim(0, 65)
    save(fig, "qas2_detection_recovery.png")


def qas3():
    p = HERE / "qas3_security/results/attempts.json"
    if not p.exists():
        print("QAS-3 results missing")
        return
    rows = json.loads(p.read_text(encoding="utf-8"))
    fig, axs = plt.subplots(1, 2, figsize=(10, 3.8))
    names = list(dict.fromkeys(r["attempt"] for r in rows))
    tot = [sum(1 for r in rows if r["attempt"] == nm) for nm in names]
    rej = [sum(1 for r in rows if r["attempt"] == nm and r["status"] in (401, 403)) for nm in names]
    axs[0].barh(names, tot, color="#e8ecf4", label="attempted")
    axs[0].barh(names, rej, color=NAVY, height=0.5, label="rejected (401/403)")
    axs[0].invert_yaxis()
    axs[0].tick_params(axis="y", labelsize=7)
    axs[0].set_title("Attempts per scenario (5 rounds)")
    axs[0].legend(frameon=False, fontsize=7, loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=2)
    lat = [r["logged_after_s"] for r in rows if r.get("logged_after_s") is not None]
    axs[1].hist(lat, bins=15, color=GOLD)
    axs[1].axvline(1, color=RED, ls="--", label="threshold 1 s")
    axs[1].set_title("Denial logged after (s)")
    axs[1].legend(frameon=False)
    save(fig, "qas3_unauthorised_attempts.png")


def qas8():
    p = HERE / "qas8_egress/results/gate_attempts.json"
    if not p.exists():
        print("QAS-8 results missing")
        return
    rows = json.loads(p.read_text(encoding="utf-8"))
    s = load("qas8_egress/results/summary.json")
    fig, axs = plt.subplots(1, 2, figsize=(8.5, 3.2))
    axs[0].bar(["gate blocked", "network blocked"], [s["gate_blocked"], s["network_blocked"]], color=[NAVY, GOLD])
    axs[0].axhline(20, color=GREY, ls=":", label="attempts per part = 20")
    axs[0].set_ylim(0, 22)
    axs[0].legend(frameon=False, fontsize=8)
    axs[0].set_title("Restricted-data egress attempts")
    axs[1].plot([r["n"] for r in rows], [r["logged_after_s"] or 0 for r in rows], "o-", color=NAVY)
    axs[1].axhline(1, color=RED, ls="--", label="threshold 1 s")
    axs[1].set_xlabel("attempt")
    axs[1].set_ylabel("logged after (s)")
    axs[1].legend(frameon=False)
    axs[1].set_title("Audit latency per blocked attempt")
    save(fig, "qas8_egress.png")


if __name__ == "__main__":
    qas1()
    qas2()
    qas3()
    qas8()
