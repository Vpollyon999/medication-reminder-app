// Safety net when no phone is polling: advance reminders and send queued alerts every minute.
import { getStore } from "@netlify/blobs";
import { loadConfig } from "../../src/config.mjs";
import { createAgent } from "../../src/agent/agent.mjs";
import { createSender } from "../../src/services/notify.mjs";
import { blobStore } from "../../src/store/store.mjs";
import { runTick } from "../../src/http/api.mjs";

export default async function tick() {
  const config = loadConfig();
  await runTick({
    config,
    store: blobStore(getStore({ name: "fekerni", consistency: "strong" })),
    agent: createAgent(config),
    send: createSender(config),
  });
}

export const config = { schedule: "* * * * *" };
