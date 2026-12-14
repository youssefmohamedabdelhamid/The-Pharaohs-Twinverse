// Usage: node pdf.mjs in.html out.pdf "footer text"
import { createRequire } from 'module';
const require = createRequire('/opt/node22/lib/node_modules/');
const { chromium } = require('playwright');
const [, , inp, out, foot] = process.argv;
const b = await chromium.launch();
const p = await b.newPage();
await p.goto('file://' + inp, { waitUntil: 'load' });
await p.pdf({
  path: out, format: 'A4', printBackground: true, displayHeaderFooter: true,
  headerTemplate: '<span></span>',
  footerTemplate: `<div style="font-size:7.5pt;color:#666;width:100%;padding:0 16mm;display:flex;justify-content:space-between;font-family:sans-serif"><span>${foot}</span><span>Page <span class="pageNumber"></span> of <span class="totalPages"></span></span></div>`,
  margin: { top: '16mm', bottom: '18mm', left: '16mm', right: '16mm' },
});
await b.close();
