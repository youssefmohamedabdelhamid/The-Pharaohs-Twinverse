"""Pick real sessions created by the e2e run and prepare one session with an unvalidated AI mask
(for the mask-editor screenshot). Writes ids.json for capture.mjs."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "experiments"))
from common import MANIFEST, ok, prepared_capture, wait_job  # noqa: E402

sessions = ok("lc.demo", "GET", "sessions")
def latest(case_id):
    acc = next(c for c in MANIFEST["cases"] if c["case_id"] == case_id)["artifact"]["accession_number"]
    return next(s for s in sessions if s["artifact"]["accession_number"] == acc and s["label"].startswith("E2E run"))
ids = {f"case{c}": latest(c)["id"] for c in ["1", "2", "3", "4", "5", "6"]}
ids["artifact2"] = latest("2")["artifact"]["id"]
p = prepared_capture(next(c for c in MANIFEST["cases"] if c["case_id"] == "2"), "Screenshot: review in progress")
wait_job(ok("co.demo", "POST", f"captures/{p['capture']['id']}/analysis-jobs")["job"]["id"])
ids["review"] = p["session"]["id"]
# Make case 2's signed package (with the GR-approved restoration hypothesis) the exhibit's current package.
pack = next(x for x in ok("mc.demo", "GET", f"sessions/{ids['case2']}/publication")["packs"] if x["status"] == "approved")
wait_job(ok("mc.demo", "POST", f"visitor-packs/{pack['id']}/packages")["job"]["id"])
Path(__file__).with_name("ids.json").write_text(json.dumps(ids, indent=2))
print(ids)
