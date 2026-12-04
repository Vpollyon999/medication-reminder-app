// Local development server: npm start
import { createServer } from "node:http";
import { loadConfig } from "./src/config.mjs";
import { createAgent } from "./src/agent/agent.mjs";
import { createSender } from "./src/services/notify.mjs";
import { fileStore } from "./src/store/store.mjs";
import { createApi, runTick } from "./src/http/api.mjs";

const config = loadConfig();
const deps = {
  config,
  store: fileStore(".data/household.json"),
  agent: createAgent(config),
  send: createSender(config),
};
const handle = createApi(deps);
const port = Number(process.env.PORT) || 8787;

createServer(async (req, res) => {
  const chunks = [];
  let size = 0;
  for await (const chunk of req) {
    size += chunk.length;
    if (size > 100_000) return res.writeHead(413).end();
    chunks.push(chunk);
  }
  const hasBody = !["GET", "HEAD"].includes(req.method);
  const response = await handle(new Request(`http://localhost:${port}${req.url}`, {
    method: req.method, headers: req.headers, body: hasBody ? Buffer.concat(chunks) : undefined,
  }));
  res.writeHead(response.status, Object.fromEntries(response.headers));
  res.end(await response.text());
}).listen(port, () => console.log(`FEKERNI API on http://localhost:${port}/api/health`));

setInterval(() => runTick(deps).catch((e) => console.error(e)), 5000);
