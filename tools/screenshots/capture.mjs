// Real screenshots of the running prototype (Playwright + Chromium). Usage: node capture.mjs <outDir>
import { createRequire } from "module";
import fs from "fs";
const require = createRequire(import.meta.url);
const { chromium } = require("/opt/node22/lib/node_modules/playwright");
const ids = JSON.parse(fs.readFileSync(new URL("./ids.json", import.meta.url)));
const OUT = process.argv[2] || "shots";
const WEB = process.env.WEB || "http://localhost:8080";
const EXHIBIT = process.env.EXHIBIT || "http://localhost:8090";
const PW = process.env.DEMO_PASSWORD || "StatueTwin-Demo-2026";
fs.mkdirSync(OUT, { recursive: true });

const browser = await chromium.launch({ args: ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"] });
const shot = async (page, name, opts = {}) => {
  await page.waitForTimeout(opts.wait ?? 900);
  await page.screenshot({ path: `${OUT}/${name}.png`, fullPage: opts.full ?? false });
  console.log("saved", name);
};
async function as(user) {
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await ctx.newPage();
  await page.goto(WEB);
  await page.selectOption("select", user);
  await page.fill("input[type=password]", PW);
  await page.click("button.primary");
  await page.waitForSelector(".side");
  return { ctx, page };
}
const go = async (page, path, sel) => { await page.goto(WEB + path); if (sel) await page.waitForSelector(sel, { timeout: 20000 }); };

{ // login page
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await ctx.newPage();
  await page.goto(WEB);
  await shot(page, "01_login");
  await ctx.close();
}
{ const { ctx, page } = await as("ft.demo");
  await shot(page, "02_dashboard_field_technician");
  await go(page, `/sessions/${ids.case6}`, ".capture"); await shot(page, "05_qc_rejected_case6", { full: true });
  await ctx.close(); }
{ const { ctx, page } = await as("co.demo");
  await go(page, "/artifacts", ".card.art"); await shot(page, "03_artifacts");
  await go(page, `/artifacts/${ids.artifact2}`, "dl"); await shot(page, "04_artifact_detail_history", { full: true });
  await go(page, `/sessions/${ids.case2}`, ".capture"); await shot(page, "06_session_photos_qc", { full: true });
  await go(page, `/sessions/${ids.review}/masks`, "table"); await shot(page, "07_ai_mask_proposal_simulated", { wait: 1800 });
  await page.click("text=Edit in mask editor");
  await page.waitForSelector("canvas.maskc"); await page.waitForTimeout(2000);
  const box = await page.locator("canvas.maskc").boundingBox();
  await page.mouse.move(box.x + box.width * 0.30, box.y + box.height * 0.80);
  await page.mouse.down();
  for (let i = 0; i < 20; i++) await page.mouse.move(box.x + box.width * (0.30 + i * 0.008), box.y + box.height * (0.80 + i * 0.002));
  await page.mouse.up();
  await shot(page, "08_mask_editor_brush_eraser", { full: true });
  await go(page, `/sessions/${ids.case2}/masks`, "table"); await shot(page, "09_mask_versions_gf_validated", { wait: 1800, full: true });
  await go(page, `/sessions/${ids.case2}/measure`, "dl"); await shot(page, "10_measurements_not_calibrated", { full: true });
  await go(page, `/sessions/${ids.case4}/measure`, "dl"); await shot(page, "10b_twin_surface_measurement_partial_case4", { full: true });
  await go(page, "/validation", "h1"); await shot(page, "11_validation_queue");
  await ctx.close(); }
{ const { ctx, page } = await as("lc.demo");
  await go(page, `/sessions/${ids.case2}/twin`, ".readiness"); await shot(page, "12_twin_mapping_complete_3d", { wait: 6000 });
  await go(page, `/sessions/${ids.case4}/twin`, ".readiness"); await shot(page, "13_twin_mapping_partial_case4", { wait: 6000 });
  await go(page, `/sessions/${ids.case5}/twin`, ".readiness"); await shot(page, "14_twin_mapping_failed_case5", { wait: 5000 });
  await go(page, `/sessions/${ids.case2}/report`, ".claim"); await shot(page, "15_condition_report_gc_approved", { full: true });
  await go(page, `/sessions/${ids.case2}/restoration`, ".compare"); await shot(page, "16_restoration_hypothesis_gr", { wait: 2000, full: true });
  await go(page, "/jobs", "table"); await shot(page, "18_jobs_progress_attempts", { wait: 2000 });
  await go(page, "/audit", "table"); await page.click("text=Verify hash chain"); await shot(page, "19_audit_trail_hash_chain", { wait: 2500 });
  await ctx.close(); }
{ const { ctx, page } = await as("mc.demo");
  await go(page, `/sessions/${ids.case2}/publication`, ".readiness"); await shot(page, "17_publication_gp_signed_package", { full: true });
  await go(page, `/sessions/${ids.case5}/publication`, ".readiness"); await shot(page, "17b_publication_blocked_case5");
  await ctx.close(); }
{ const { ctx, page } = await as("admin.demo");
  await go(page, "/admin", "table"); await shot(page, "20_admin_users_registry_corpus", { full: true });
  await ctx.close(); }
{ const { ctx, page } = await as("re.demo");
  await shot(page, "21_dashboard_researcher_limited_menu");
  await ctx.close(); }
{ const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 } });
  const page = await ctx.newPage();
  await page.goto(EXHIBIT); await page.waitForSelector(".story");
  await shot(page, "22_exhibit_screen_simulation_en", { wait: 6000 });
  await page.click(".chips button >> nth=0"); await shot(page, "23_exhibit_answer_bank", { wait: 800 });
  await page.fill(".ask input", "Will the statue be repaired next year?"); await page.click(".ask form button");
  await shot(page, "24_exhibit_refusal_fallback", { wait: 800 });
  await page.click("header button"); await shot(page, "25_exhibit_arabic", { wait: 4000 });
  await ctx.close(); }
await browser.close();
