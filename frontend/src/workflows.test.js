import test from "node:test";
import assert from "node:assert/strict";
import { deleteDataset, getDataset, listDatasets, runDatasetQuery, uploadDataset } from "./workflows.js";

test("dataset list and schema workflows call the expected API routes", async () => {
  const calls = [];
  const client = { get: async (path) => { calls.push(path); return { data: path.endsWith("datasets") ? [{ dataset_id: "d1" }] : { dataset_id: "d1", sheets: [] } }; } };
  assert.equal((await listDatasets(client))[0].dataset_id, "d1");
  assert.equal((await getDataset(client, "d1")).dataset_id, "d1");
  assert.deepEqual(calls, ["/api/v1/datasets", "/api/v1/datasets/d1"]);
});

test("upload and question workflows preserve the selected file and trimmed question", async () => {
  const calls = [];
  const client = { post: async (path, body) => { calls.push([path, body]); return { data: { dataset_id: "d1", mode: "mock" } }; } };
  const file = new Blob(["name\nAda\n"], { type: "text/csv" });
  assert.equal((await uploadDataset(client, file)).dataset_id, "d1");
  assert.equal((await runDatasetQuery(client, "d1", "  Show sample rows  ")).mode, "mock");
  assert.equal(calls[0][0], "/api/v1/datasets");
  assert.ok(calls[0][1] instanceof FormData);
  assert.ok(calls[0][1].get("file") instanceof Blob);
  assert.deepEqual(calls[1], ["/api/v1/datasets/d1/queries", { question: "Show sample rows" }]);
});

test("delete workflow targets only the selected dataset", async () => {
  let deletedPath = "";
  await deleteDataset({ delete: async (path) => { deletedPath = path; } }, "d2");
  assert.equal(deletedPath, "/api/v1/datasets/d2");
});
