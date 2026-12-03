import test from "node:test";
import assert from "node:assert/strict";
import { apiErrorMessage, buildChartData, formatCell } from "./utils.js";

test("API error helper prefers the safe structured message", () => {
  assert.equal(apiErrorMessage({ response: { data: { error: { message: "Unsupported file" } } } }), "Unsupported file");
  assert.equal(apiErrorMessage({ message: "Network unavailable" }), "Network unavailable");
  assert.equal(apiErrorMessage({}), "Request failed.");
});

test("chart helper returns labels and values only when chart metadata is present", () => {
  assert.equal(buildChartData(null), null);
  assert.deepEqual(buildChartData({
    columns: ["region", "sales"],
    chart: { labels: ["North"], values: [12] },
  }), { labels: ["North"], datasets: [{ label: "sales", data: [12], backgroundColor: "#4f7cf7" }] });
});

test("table cells convert safely to display strings", () => {
  assert.equal(formatCell(null), "");
  assert.equal(formatCell(12), "12");
  assert.equal(formatCell({ name: "Ada" }), '{"name":"Ada"}');
});
