// One HTML file with everything inside, so nobody needs Node to install Photos: ../index.html
import { createHash } from "node:crypto";
import { writeFileSync } from "node:fs";
import { build } from "esbuild";

const { outputFiles } = await build({
  entryPoints: ["src/main.tsx"],
  bundle: true,
  minify: true,
  write: false,
  outdir: "out",
  target: ["safari17"],
  jsx: "automatic",
  define: { "process.env.NODE_ENV": '"production"' },
  loader: { ".svg": "dataurl" },
  legalComments: "none",
  charset: "utf8",
});
const text = (end) => outputFiles.find((file) => file.path.endsWith(end)).text.trim();
const script = text(".js").replaceAll("</script", "<\\/script");
const hash = createHash("sha256").update(script).digest("base64");
// Only this script runs, and nothing reaches the network.
const policy = `default-src 'none'; script-src 'sha256-${hash}'; style-src 'unsafe-inline'; connect-src 'self' bonpland-photos:; img-src data:`;
writeFileSync(
  "../index.html",
  `<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="${policy}">
<meta name="viewport" content="width=device-width">
<title>Photos</title>
<style>${text(".css")}</style>
<div id="root"></div>
<script>${script}</script>
</html>
`,
);
console.log(`index.html: ${Math.round((script.length + text(".css").length) / 1024)} KB`);
