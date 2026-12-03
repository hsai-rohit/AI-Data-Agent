export async function listDatasets(client) {
  const response = await client.get("/api/v1/datasets");
  return response.data;
}

export async function getDataset(client, datasetId) {
  const response = await client.get(`/api/v1/datasets/${datasetId}`);
  return response.data;
}

export async function uploadDataset(client, file) {
  const form = new FormData();
  form.append("file", file);
  const response = await client.post("/api/v1/datasets", form);
  return response.data;
}

export async function runDatasetQuery(client, datasetId, question) {
  const response = await client.post(`/api/v1/datasets/${datasetId}/queries`, { question: question.trim() });
  return response.data;
}

export async function deleteDataset(client, datasetId) {
  await client.delete(`/api/v1/datasets/${datasetId}`);
}
