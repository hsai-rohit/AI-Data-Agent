export function apiErrorMessage(error) {
  return error?.response?.data?.error?.message
    || error?.response?.data?.detail
    || error?.message
    || "Request failed.";
}

export function buildChartData(result) {
  if (!result?.chart || !Array.isArray(result.columns) || result.columns.length < 2) return null;
  return {
    labels: result.chart.labels,
    datasets: [{ label: result.columns[1], data: result.chart.values, backgroundColor: "#4f7cf7" }],
  };
}

export function formatCell(value) {
  if (value === null || value === undefined) return "";
  if (typeof value === "object") return JSON.stringify(value);
  return String(value);
}
