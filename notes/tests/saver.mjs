// Run with node notes/tests/saver.mjs. Simulate input while a previous job is waiting on SQLite.
import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { readFileSync } from "node:fs";

const require = createRequire(new URL("../ui/package.json", import.meta.url));
const source = readFileSync(new URL("../ui/src/saver.ts", import.meta.url), "utf8");
const { code } = require("esbuild").transformSync(source, { loader: "ts" });
const { Saver } = await import("data:text/javascript;base64," + Buffer.from(code).toString("base64"));

const writes = [];
const errors = [];
const saver = new Saver((error) => errors.push(error));
saver.later("session", async () => {
  saver.later("settings", async () => writes.push("new"));
  saver.drop("closed");
});
saver.later("settings", async () => writes.push("old"));
saver.later("closed", async () => writes.push("discarded"));
await saver.flush();
await saver.flush();
assert.deepEqual(writes, ["new"]);

let full = true;
saver.later("note", async () => { if (full) throw new Error("full"); });
saver.later("session", async () => {});
await saver.flush();
assert.equal(errors.at(-1)?.message, "full");
assert.equal(saver.failed, true);
full = false;
await saver.flush();
assert.equal(errors.at(-1), null);
assert.equal(saver.failed, false);
console.log("ok queued edits, discarded drafts and write errors");
