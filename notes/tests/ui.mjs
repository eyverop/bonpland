// The page in Chrome over the real storage: node tests/ui.mjs [folder for the pictures]
// CHROME is the path of the browser, PYTHON the interpreter.
import "./saver.mjs";
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { mkdirSync, mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

const here = fileURLToPath(new URL(".", import.meta.url));
const puppeteer = createRequire(join(here, "../ui/package.json"))("puppeteer-core");
const pictures = process.argv[2];
if (pictures) mkdirSync(pictures, { recursive: true });
const home = mkdtempSync(join(tmpdir(), "notes-"));
const wait = (time) => new Promise((resolve) => setTimeout(resolve, time));
let server;
const serve = (language = "en_US", folder = home) =>
  new Promise((resolve) => {
    server = spawn(process.env.PYTHON || "python3", [join(here, "server.py"), folder, language], { stdio: ["ignore", "pipe", "inherit"] });
    server.stdout.once("data", resolve);
  });
let killed = false; // what the page was asking for at that moment gets no answer
const kill = () => ((killed = true), new Promise((resolve) => (server.once("exit", resolve), server.kill("SIGKILL"))));

await serve();
const browser = await puppeteer.launch({ executablePath: process.env.CHROME || "/usr/bin/google-chrome", args: ["--no-sandbox", "--lang=en-US"] });
const errors = [];
let page;
const open = async () => {
  killed = false;
  page = await browser.newPage();
  await page.setViewport({ width: 1280, height: 800 });
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (line) => line.type() === "error" && !/400|404/.test(line.text()) && !(killed && /net::ERR_/.test(line.text())) && errors.push(line.text()));
  await page.goto("http://127.0.0.1:8391/");
  await page.waitForSelector(".strip", { timeout: 8000 });
  await wait(300);
};
const text = (selector) => page.$eval(selector, (element) => element.innerText);
const all = (selector) => page.$$eval(selector, (list) => list.map((element) => element.innerText.trim()));
const cycle = async (by) => (await page.evaluate((by) => __notes.event("cycle", by), by), await wait(150)); // the application sees Ctrl+Tab first
const press = async (...keys) => {
  for (const key of keys.slice(0, -1)) await page.keyboard.down(key);
  await page.keyboard.press(keys.at(-1));
  for (const key of keys.slice(0, -1).reverse()) await page.keyboard.up(key);
  await wait(120);
};
const shot = async (name) => pictures && page.screenshot({ path: join(pictures, name + ".png") });
const call = (name, args) => page.evaluate(async (name, args) => (await fetch("/call", { method: "POST", body: JSON.stringify({ name, args }) })).json(), name, args);
/** Checks again until it holds, for up to three seconds. */
const soon = async (check) => {
  for (let left = 30; ; left--) {
    try {
      return await check();
    } catch (error) {
      if (!left) throw error;
      await wait(100);
    }
  }
};
const step = async (name, run) => {
  await run();
  console.log("ok", name);
};

try {
  await open();
  await step("the first start opens the welcome note", async () => {
    assert.match(await text(".page h1"), /Welcome to Notes/);
    assert.equal((await all(".tab")).length, 1);
    await shot("welcome");
  });

  await step("typing makes a note, with its shortcuts", async () => {
    await press("Control", "t");
    await wait(200);
    await page.keyboard.type("Shopping list");
    await page.keyboard.press("Enter");
    await page.keyboard.type("For **Sunday** with #family and https://example.com/a now");
    await page.keyboard.press("Enter");
    await page.keyboard.type("# Fruit");
    await page.keyboard.press("Enter");
    await page.keyboard.type("[] Apples");
    await page.keyboard.press("Enter");
    await page.keyboard.type("Pears");
    await page.keyboard.press("Enter");
    await page.keyboard.press("Enter");
    await page.keyboard.type("1. One");
    await page.keyboard.press("Enter");
    await page.keyboard.press("Tab");
    await page.keyboard.type("Inner");
    await page.keyboard.press("Enter");
    await press("Shift", "Tab");
    await page.keyboard.type("Two");
    await page.keyboard.press("Enter");
    await page.keyboard.press("Enter");
    await page.keyboard.type("See >>Welc");
    await wait(250);
    await page.keyboard.press("Enter");
    await page.keyboard.type("today");
    await wait(900);
    const { items } = await call("list", { view: "all" });
    const note = await call("detail", { identifier: items.find((item) => item.title === "Shopping list").identifier });
    assert.deepEqual(note.blocks.map((block) => block.style), ["title", "body", "heading", "checklist", "checklist", "numbered", "numbered", "numbered", "body"]);
    assert.deepEqual(note.blocks[1].runs[1], { text: "Sunday", bold: true });
    assert.equal(note.blocks[6].indent, 1);
    assert.deepEqual(note.tags, ["family"]);
    assert.equal(note.links.length, 2);
    assert.match(note.blocks[8].runs[1].link, /^note:/);
    assert.equal(await text(".tab.on"), "Shopping list");
    assert.match(await text(".row.current"), /Shopping list/);
    await shot("typed");
  });

  await step("a checklist is marked with a click", async () => {
    await page.click(".check");
    await soon(async () => assert.equal((await call("list", { view: "search", query: "title:shopping" })).items[0].checklist.done, 1));
  });

  await step("a sudden end loses nothing and everything comes back as it was", async () => {
    await page.keyboard.press("End");
    await press("Control", "End");
    await page.keyboard.type(" and the last words");
    await wait(450);
    const before = { tabs: await all(".tab"), text: await text(".page") };
    await kill();
    await page.close();
    await serve();
    await open();
    assert.deepEqual({ tabs: await all(".tab"), text: await text(".page") }, before);
    await page.keyboard.type("!");
    assert.match(await text(".page"), /and the last words!$/);
  });

  await step("undo, tabs, and a blank note that does not stay", async () => {
    await press("Control", "z");
    await press("Control", "t");
    await soon(async () => assert.equal((await all(".tab")).length, 3));
    await press("Control", "w");
    await soon(async () => assert.equal((await all(".tab")).length, 2));
    await soon(async () => assert.equal((await call("list", { view: "all" })).total, 2)); // the page hides the tab first
    await cycle(1);
    assert.equal(await text(".tab.on"), "Welcome to Notes");
    await press("Control", "Shift", "T");
    assert.equal((await all(".tab")).length, 3);
    await press("Control", "w");
    const boxes = await page.$$eval(".tab", (list) => list.map((tab) => tab.getBoundingClientRect().x));
    await page.mouse.move(boxes[0] + 40, 18);
    await page.mouse.down();
    await page.mouse.move(boxes[1] + 90, 18, { steps: 5 });
    await page.mouse.up();
    assert.deepEqual(await all(".tab"), ["Shopping list", "Welcome to Notes"]);
  });

  await step("a text file keeps its changes without being saved", async () => {
    const path = join(home, "todo.txt");
    writeFileSync(path, "first\r\nsecond\r\n");
    writeFileSync(join(home, "choose_open.json"), JSON.stringify([path]));
    await press("Control", "o");
    await soon(async () => assert.equal(await page.$eval("textarea:focus", (box) => box.value), "first\nsecond\n")); // the tab comes before the text
    assert.equal(await text(".tab.on"), "todo.txt");
    await page.keyboard.type("zero ");
    await wait(450);
    assert.ok(await page.$(".tab.on.dirty"));
    assert.equal(readFileSync(path, "utf8"), "first\r\nsecond\r\n");
    await kill();
    await page.close();
    await serve();
    await open();
    assert.equal(await page.$eval("textarea", (box) => box.value), "zero first\nsecond\n");
    assert.ok(await page.$(".tab.on.dirty"));
    await shot("file");
    // A tab gives back its cursor, also the first time since the start.
    await cycle(-1);
    await soon(async () => assert.notEqual(await text(".tab.on"), "todo.txt"));
    await wait(200);
    await page.keyboard.type("typed ");
    await soon(async () => assert.match(await text(".page"), /typed /));
    for (let i = 0; i < 6; i++) await page.keyboard.press("Backspace");
    await cycle(1);
    await press("Control", "w");
    assert.match(await text(".sheet"), /Save the changes to “todo.txt”/);
    await shot("file-close");
    await page.keyboard.press("Escape");
    await press("Control", "s");
    await soon(async () => assert.equal(readFileSync(path, "utf8"), "zero first\r\nsecond\r\n"));
    assert.equal(await page.$(".tab.dirty"), null);
    writeFileSync(path, "from outside\r\n");
    await page.keyboard.type("x");
    await press("Control", "s");
    await soon(async () => assert.match(await text(".notice"), /changed outside/));
    assert.equal(readFileSync(path, "utf8"), "from outside\r\n");
    await page.click(".notice button");
    await soon(async () => assert.equal(await page.$eval("textarea", (box) => box.value), "from outside\n"));
    await press("Control", "w");
    await soon(async () => assert.equal((await all(".tab")).length, 2));
  });

  await step("search, delete, undo, folders and the palette", async () => {
    await press("Control", "f");
    await page.keyboard.type("tag:family");
    await page.keyboard.press("Enter");
    await page.keyboard.press("Enter");
    await soon(async () => assert.equal((await all(".row")).length, 1));
    await page.click(".row");
    await page.evaluate(() => document.activeElement.blur());
    await page.keyboard.press("Delete");
    await soon(async () => assert.equal((await all(".row")).length, 0));
    await page.click(".toast button");
    await soon(async () => assert.equal((await all(".row")).length, 1));
    await press("Control", "Shift", "N");
    await page.keyboard.type("Home");
    await page.keyboard.press("Enter");
    await soon(async () => assert.equal(await text(".list-title h1"), "Home"));
    await press("Control", "k");
    await page.keyboard.type("shopping");
    await wait(250);
    await shot("palette");
    await page.keyboard.press("Enter");
    await soon(async () => assert.match(await text(".page h1"), /Shopping list/));
  });

  await step("a picture and a table from the clipboard", async () => {
    await page.click(".page");
    await press("Control", "End");
    await page.evaluate(async () => {
      const canvas = Object.assign(document.createElement("canvas"), { width: 300, height: 120 });
      const draw = canvas.getContext("2d");
      draw.fillStyle = "#e3a500";
      draw.fillRect(0, 0, 300, 120);
      const blob = await new Promise((done) => canvas.toBlob(done));
      const data = new DataTransfer();
      data.items.add(new File([blob], "square.png", { type: "image/png" }));
      document.querySelector(".page").dispatchEvent(new ClipboardEvent("paste", { clipboardData: data, bubbles: true, cancelable: true }));
    });
    await wait(600);
    await page.evaluate(() => {
      const data = new DataTransfer();
      data.setData("text/html", "<script>window.bad = 1</script><img src=x onerror='window.bad = 1'><table><tr><th>A</th><th>B</th></tr><tr><td>1</td><td><b>2</b></td></tr></table><ul><li><p>one</p><ul><li>two</li></ul></li></ul>");
      data.setData("text/plain", "A B");
      document.querySelector(".page").dispatchEvent(new ClipboardEvent("paste", { clipboardData: data, bubbles: true, cancelable: true }));
    });
    await wait(900);
    const row = (await call("list", { view: "search", query: "has:image has:table" })).items[0];
    assert.ok(row?.thumb);
    const { blocks } = await call("detail", { identifier: row.identifier });
    assert.deepEqual(blocks.find((block) => block.style === "table").rows, [[[{ text: "A" }], [{ text: "B" }]], [[{ text: "1" }], [{ text: "2", bold: true }]]]);
    assert.deepEqual(blocks.slice(-2).map((block) => [block.style, block.indent || 0, block.runs[0].text]), [["bulleted", 0, "one"], ["bulleted", 1, "two"]]);
    assert.equal(await page.evaluate(() => window.bad), undefined);
    assert.ok(await page.$eval(".figure img", (image) => image.naturalWidth === 300));
    await shot("pasted");
  });
  await step("each drawing tool leaves its own mark, and undo and redo keep it to the pixel", async () => {
    await press("Control", "t");
    await page.keyboard.type("Sketch");
    await page.click('.reader-bar button[title="Drawing"]');
    const picture = () => page.$eval(".sketch canvas", (canvas) => canvas.toDataURL());
    const box = await (await page.$(".sketch canvas")).boundingBox();
    const drag = async (row) => {
      const y = box.y + 30 + row * ((box.height - 60) / 7);
      await page.mouse.move(box.x + 40, y);
      await page.mouse.down();
      for (let i = 1; i <= 40; i++) await page.mouse.move(box.x + 40 + i * ((box.width - 80) / 40), y + Math.sin(i / 5) * 16);
      await page.mouse.up();
    };
    // Ctrl+Z at the very moment the pen lifts takes that stroke away.
    await drag(3);
    const mark = await picture();
    await press("Control", "z");
    const blank = await picture();
    assert.notEqual(blank, mark);
    await page.evaluate(() => addEventListener("lostpointercapture", () => {
      document.querySelector(".sketch canvas").dispatchEvent(new KeyboardEvent("keydown", { key: "z", ctrlKey: true, bubbles: true, cancelable: true }));
    }, { once: true }));
    await drag(3);
    await wait(120);
    assert.equal(await picture(), blank, "the stroke is still there");
    const marks = new Set();
    const names = ["Pen", "Monoline", "Marker", "Pencil", "Crayon", "Fountain Pen", "Reed", "Watercolor"];
    const pick = async (name) => {
      await page.click(".tool-pick");
      const items = await page.$$eval(".palette-tools .menu-item", (list) => list.map((item) => item.innerText.trim()));
      assert.deepEqual(items, [...names, "Eraser"]);
      await (await page.$$(".palette-tools .menu-item"))[items.indexOf(name)].click();
    };
    // The same stroke with each tool gives a different picture.
    for (const name of names) {
      await pick(name);
      await drag(3);
      marks.add(await picture());
      await press("Control", "z");
    }
    assert.equal(marks.size, names.length);
    for (const [row, name] of names.entries()) {
      await pick(name);
      await drag(row);
    }
    const drawn = await picture();
    for (let i = 0; i < names.length; i++) await press("Control", "z");
    assert.notEqual(await picture(), drawn);
    for (let i = 0; i < names.length; i++) await press("Control", "Shift", "Z");
    assert.equal(await picture(), drawn);
    await shot("brushes");
    await pick("Eraser");
    await drag(3);
    assert.notEqual(await picture(), drawn);
    await page.setViewport({ width: 800, height: 500 });
    await page.click(".tool-pick");
    await wait(300);
    assert.ok(await page.$eval(".palette-tools", (menu) => menu.getBoundingClientRect().top >= 0 && menu.scrollHeight <= menu.clientHeight + 1));
    await shot("brushes-menu-small");
  });
  assert.deepEqual(errors, []);
} catch (error) {
  await shot("failure");
  console.error(await page.evaluate(() => [document.activeElement.className, ...window.__sent.slice(-12)].join(" ")));
  console.error(errors.join("\n"));
  throw error;
} finally {
  await browser.close();
  server.kill("SIGKILL");
}
