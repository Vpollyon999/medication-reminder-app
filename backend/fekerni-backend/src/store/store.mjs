// One JSON document per household. update(fn) is atomic; fn must be synchronous.
import { readFile, writeFile, rename, mkdir } from "node:fs/promises";
import { dirname } from "node:path";
import { emptyState } from "../services/orchestrator.mjs";

function serial() {
  let tail = Promise.resolve();
  return (job) => {
    const run = tail.then(job);
    tail = run.catch(() => {});
    return run;
  };
}

export function memoryStore(initial = emptyState()) {
  let state = structuredClone(initial);
  const lock = serial();
  return {
    update: (fn) => lock(async () => {
      const draft = structuredClone(state);
      const result = fn(draft);
      state = draft;
      return structuredClone(result);
    }),
  };
}

export function fileStore(path) {
  const lock = serial();
  return {
    update: (fn) => lock(async () => {
      let state;
      try {
        state = JSON.parse(await readFile(path, "utf8"));
      } catch (err) {
        if (err.code !== "ENOENT") throw err;
        state = emptyState();
      }
      const result = fn(state);
      await mkdir(dirname(path), { recursive: true });
      await writeFile(`${path}.tmp`, JSON.stringify(state));
      await rename(`${path}.tmp`, path);
      return structuredClone(result);
    }),
  };
}

// Netlify Blobs with a compare-and-swap, so a Done tap and the cron cannot overwrite each other.
export function blobStore(blobs, key = "household") {
  return {
    async update(fn) {
      for (let attempt = 0; attempt < 8; attempt++) {
        const found = await blobs.getWithMetadata(key, { type: "json", consistency: "strong" });
        const state = found?.data ?? emptyState();
        const before = JSON.stringify(state);
        const result = fn(state);
        if (found && JSON.stringify(state) === before) return structuredClone(result); // read only
        const condition = found ? { onlyIfMatch: found.etag } : { onlyIfNew: true };
        const { modified } = await blobs.setJSON(key, state, condition);
        if (modified) return structuredClone(result);
        await new Promise((r) => setTimeout(r, 25 * (attempt + 1)));
      }
      throw new Error("Could not save: too many concurrent writes.");
    },
  };
}
