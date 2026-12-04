import { getStore } from "@netlify/blobs";
import { loadConfig } from "../../src/config.mjs";
import { createAgent } from "../../src/agent/agent.mjs";
import { createSender } from "../../src/services/notify.mjs";
import { blobStore } from "../../src/store/store.mjs";
import { createApi } from "../../src/http/api.mjs";

export default async function api(req) {
  const config = loadConfig();
  return createApi({
    config,
    store: blobStore(getStore({ name: "fekerni", consistency: "strong" })),
    agent: createAgent(config),
    send: createSender(config),
  })(req);
}

export const config = { path: "/api/*" };
