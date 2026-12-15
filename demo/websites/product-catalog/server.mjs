import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const HOST = process.env.DEMO_HOST || "127.0.0.1";
const PORT = Number.parseInt(process.env.DEMO_PORT || "8080", 10);
if (!["127.0.0.1", "localhost", "::1"].includes(HOST)) throw new Error("Demo Lab must bind loopback.");
const initial = () => ({ revision: 0, ids: false, labels: false, position: false, structure: false, fields: false, ambiguity: false, missing: false, priceDelta: 0,
  items: JSON.parse(fs.readFileSync(path.join(__dirname, "dataset_v1.json"), "utf8")).items });
let lab = initial();
function json(res, status, body) { res.writeHead(status, { "Content-Type": "application/json", "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff" }); res.end(JSON.stringify(body)); }

const MIME_TYPES = {
  ".html": "text/html; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".js": "application/javascript; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".svg": "image/svg+xml",
  ".png": "image/png",
};

const server = http.createServer((req, res) => {
  const reqUrl = new URL(req.url || "/", `http://${HOST}:${PORT}`);
  if (!/^(127\.0\.0\.1|localhost|\[::1\])(:\d+)?$/.test(req.headers.host || "")) return json(res, 403, { error: "Local host required" });
  if (reqUrl.pathname === "/api/lab/state" && req.method === "GET") return json(res, 200, lab);
  if (reqUrl.pathname === "/api/lab/mutate" && req.method === "POST") {
    const origin = req.headers.origin;
    if (req.headers["x-echo-lab"] !== "local-control" || !req.headers["content-type"]?.startsWith("application/json") || (origin && origin !== `http://${req.headers.host}`)) return json(res, 403, { error: "Same-origin local control required" });
    let body = "";
    req.on("data", chunk => { body += chunk; if (body.length > 2048) req.destroy(); });
    req.on("end", () => {
      try {
        const { action } = JSON.parse(body);
        if (action === "reset") lab = initial();
        else if (["ids", "labels", "position", "structure", "fields", "ambiguity", "missing"].includes(action)) lab[action] = !lab[action];
        else if (action === "publish") {
          if (!lab.items.some(i => i.id === "ann-synthetic-004")) lab.items.push({ id: "ann-synthetic-004", title: "Aurora Finch — synthetic reasoning release", category: "Models", published_at: "2026-12-14", status: "Preview", summary: "Fictional announcement created for the Echo demonstration." });
        } else if (action === "modify") lab.items[0].status = "Synthetic update";
        else if (action === "remove") lab.items = lab.items.slice(1);
        else if (action === "price") lab.priceDelta -= 25;
        else return json(res, 422, { error: "Unknown mutation" });
        lab.revision += 1;
        json(res, 200, lab);
      } catch { json(res, 400, { error: "Invalid control request" }); }
    });
    return;
  }
  if (req.method !== "GET") return json(res, 405, { error: "Method not allowed" });
  let pathname;
  try { pathname = decodeURIComponent(reqUrl.pathname); } catch { return json(res, 400, { error: "Invalid path" }); }
  if (pathname === "/") {
    pathname = "/index.html";
  }

  const resolvedPath = path.resolve(__dirname, `.${pathname}`);
  if (!resolvedPath.startsWith(__dirname + path.sep)) {
    res.writeHead(403, { "Content-Type": "text/plain; charset=utf-8" });
    res.end("Forbidden");
    return;
  }

  fs.readFile(resolvedPath, (err, content) => {
    if (err) {
      if (err.code === "ENOENT") {
        res.writeHead(404, { "Content-Type": "text/plain; charset=utf-8" });
        res.end("Not Found");
        return;
      }
      res.writeHead(500, { "Content-Type": "text/plain; charset=utf-8" });
      res.end("Internal Server Error");
      return;
    }

    const ext = path.extname(resolvedPath).toLowerCase();
    res.writeHead(200, {
      "Content-Type": MIME_TYPES[ext] || "application/octet-stream",
      "Cache-Control": "no-store",
    });
    res.end(content);
  });
});

server.listen(PORT, HOST, () => {
  console.log(`Echo Demo Product Catalog running at http://${HOST}:${PORT}`);
});
