// Repeats draw, undo all, redo all in the real page; counts the pixels that differ. node rep.mjs PORT SECONDS [slow]
import { spawn } from "node:child_process"; import { mkdtempSync } from "node:fs"; import { tmpdir } from "node:os"; import { join } from "node:path"; import { createRequire } from "node:module"; import { writeFileSync, mkdirSync } from "node:fs"; const puppeteer = createRequire(process.cwd() + "/notes/ui/package.json")("puppeteer-core"); mkdirSync("out", { recursive: true });
const [port, secs, slow, ...flags] = process.argv.slice(2), repo = "notes/tests/server.py";
const home = mkdtempSync(join(tmpdir(), "nt-")), wait = (t) => new Promise((r) => setTimeout(r, t));
const srv = spawn("python3", [repo, home, "en_US", port], { stdio: ["ignore", "pipe", "ignore"], env: { ...process.env, PYTHONDONTWRITEBYTECODE: "1", PYTHONUTF8: "1" } });
await Promise.race([new Promise((r) => srv.stdout.once("data", r)), wait(4000)]);
const b = await puppeteer.launch({ executablePath: "/usr/bin/google-chrome", args: ["--no-sandbox", "--lang=en-US", ...flags] });
try {
  const p = await b.newPage(); await p.setViewport({ width: 1280, height: 800 }); await p.goto(`http://127.0.0.1:${port}/`); await p.waitForSelector(".strip"); await wait(500);
  if (+slow > 1) await (await p.createCDPSession()).send("Emulation.setCPUThrottlingRate", { rate: +slow });
  const press = async (...k) => { for (const x of k.slice(0, -1)) await p.keyboard.down(x); await p.keyboard.press(k.at(-1)); for (const x of k.slice(0, -1).reverse()) await p.keyboard.up(x); await wait(120); };
  await press("Control", "t"); await p.keyboard.type("Sketch"); await p.click('.reader-bar button[title="Drawing"]');
  const names = ["Pen", "Monoline", "Marker", "Pencil", "Crayon", "Fountain Pen", "Reed", "Watercolor"];
  const grab = (k) => p.$eval(".sketch canvas", (c, k) => { const u = c.toDataURL(); (window.__u ??= {})[k] = u; return u.length; }, k);
  const diff = (a, z) => p.evaluate(async (a, z) => { const px = async (u) => { const i = new Image(); i.src = u; await i.decode(); const c = new OffscreenCanvas(i.width, i.height).getContext("2d"); c.drawImage(i, 0, 0); return c.getImageData(0, 0, i.width, i.height).data; };
    if (__u[a] === __u[z]) return null; const A = await px(__u[a]), Z = await px(__u[z]); let n = 0, m = 0, t = 1e9, e = -1, l = 1e9, r = -1; for (let i = 0; i < A.length; i++) if (A[i] !== Z[i]) { n++; m = Math.max(m, Math.abs(A[i] - Z[i])); const y = (i >> 2) / 1280 | 0, x = (i >> 2) % 1280; t = Math.min(t, y); e = Math.max(e, y); l = Math.min(l, x); r = Math.max(r, x); } return { n, m, box: [l, t, r, e] }; }, a, z);
  const box = await (await p.$(".sketch canvas")).boundingBox();
  const pick = async (n) => { await p.click(".tool-pick"); const it = await p.$$eval(".palette-tools .menu-item", (l) => l.map((i) => i.innerText.trim())); await (await p.$$(".palette-tools .menu-item"))[it.indexOf(n)].click(); };
  const drag = async (row) => { const y = box.y + 30 + row * ((box.height - 60) / 7); await p.mouse.move(box.x + 40, y); await p.mouse.down(); for (let i = 1; i <= 40; i++) await p.mouse.move(box.x + 40 + i * ((box.width - 80) / 40), y + Math.sin(i / 5) * 16); await p.mouse.up(); };
  const end = Date.now() + secs * 1000; let runs = 0, bad = [];
  while (Date.now() < end && runs < 3) {
    for (const n of names) { await pick(n); await drag(3); await grab("one"); await press("Control", "z"); }
    for (const [r, n] of names.entries()) { await pick(n); await drag(r); }
    await grab("a"); await wait(150); await grab("late");
    for (let i = 0; i < 8; i++) await press("Control", "z");
    for (let i = 0; i < 8; i++) await press("Control", "Shift", "Z");
    await grab("b"); await wait(400); await grab("c"); runs++;
    const d = await diff("a", "b"); if (d) for (const k of ["a", "late", "b", "c"]) writeFileSync(`out/${port}-${runs}-${k}.png`, Buffer.from((await p.evaluate((k) => __u[k], k)).split(",")[1], "base64")); if (d) bad.push([runs, "a-b", d, "a-late", await diff("a", "late"), "b-c", await diff("b", "c")]);
    for (let i = 0; i < 8; i++) await press("Control", "z");
  }
  console.log(port, "slow", slow, flags.join(" "), "runs", runs, "bad", bad.length, JSON.stringify(bad.slice(0, 4)));
} finally { await b.close(); srv.kill(); }
