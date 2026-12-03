import { useCallback, useEffect, useMemo, useState } from "react";
import axios from "axios";
import { Bar } from "react-chartjs-2";
import { BarElement, CategoryScale, Chart as ChartJS, Legend, LinearScale, Title, Tooltip } from "chart.js";
import "./App.css";

ChartJS.register(CategoryScale, LinearScale, BarElement, Title, Tooltip, Legend);
const api = axios.create({ baseURL: import.meta.env.VITE_API_BASE_URL || "" });
import { apiErrorMessage, buildChartData, formatCell } from "./utils.js";
import { deleteDataset, getDataset, listDatasets, runDatasetQuery, uploadDataset } from "./workflows.js";

function App() {
  const [datasets, setDatasets] = useState([]);
  const [selectedId, setSelectedId] = useState("");
  const [selected, setSelected] = useState(null);
  const [file, setFile] = useState(null);
  const [question, setQuestion] = useState("");
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const loadDatasets = useCallback(async () => {
    try {
      const items = await listDatasets(api);
      setDatasets(items);
      if (selectedId && !items.some((item) => item.dataset_id === selectedId)) {
        setSelectedId(""); setSelected(null);
      }
    } catch (err) { setError(apiErrorMessage(err)); }
  }, [selectedId]);
  useEffect(() => { loadDatasets(); }, [loadDatasets]);
  useEffect(() => {
    if (!selectedId) { setSelected(null); return; }
    getDataset(api, selectedId).then(setSelected).catch((err) => setError(apiErrorMessage(err)));
  }, [selectedId]);

  const upload = async (event) => {
    event.preventDefault();
    if (!file) return;
    setBusy(true); setError(""); setResult(null);
    try {
      const uploaded = await uploadDataset(api, file);
      await loadDatasets(); setSelectedId(uploaded.dataset_id); setFile(null); event.target.reset();
    } catch (err) { setError(apiErrorMessage(err)); }
    finally { setBusy(false); }
  };
  const ask = async (event) => {
    event.preventDefault();
    if (!selectedId || !question.trim()) return;
    setBusy(true); setError(""); setResult(null);
    try {
      setResult(await runDatasetQuery(api, selectedId, question));
    } catch (err) { setError(apiErrorMessage(err)); }
    finally { setBusy(false); }
  };
  const removeDataset = async () => {
    if (!selectedId) return;
    setBusy(true); setError("");
    try { await deleteDataset(api, selectedId); setSelectedId(""); setSelected(null); setResult(null); await loadDatasets(); }
    catch (err) { setError(apiErrorMessage(err)); }
    finally { setBusy(false); }
  };
  const chartData = useMemo(() => buildChartData(result), [result]);

  return (
    <main className="app-shell">
      <header className="hero">
        <div className="eyebrow">LOCAL-FIRST DATA ANALYTICS</div>
        <h1>AI Data Agent</h1>
        <p>Upload a spreadsheet, inspect its structure, and explore it with natural language.</p>
        <div className="privacy-note">Your files stay in this application’s local data directory. Use synthetic data for demos.</div>
      </header>
      {error && <div className="notice error" role="alert"><strong>Something went wrong:</strong> {error}</div>}
      {busy && <div className="busy" role="status" aria-live="polite">Working…</div>}

      <section className="panel" aria-labelledby="upload-title">
        <div className="section-heading"><span className="step">01</span><div><h2 id="upload-title">Add a dataset</h2><p>CSV or Excel workbook (.xlsx, multiple sheets supported)</p></div></div>
        <form className="upload-form" onSubmit={upload}>
          <label className="file-picker">Choose file<input type="file" accept=".csv,.xlsx,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" onChange={(event) => setFile(event.target.files?.[0] || null)} /></label>
          <span className="filename">{file?.name || "No file selected"}</span>
          <button type="submit" disabled={!file || busy}>Upload dataset</button>
        </form>
      </section>

      <section className="panel" aria-labelledby="dataset-title">
        <div className="section-heading"><span className="step">02</span><div><h2 id="dataset-title">Choose a dataset</h2><p>{datasets.length} saved dataset{datasets.length === 1 ? "" : "s"}</p></div></div>
        {datasets.length ? <div className="dataset-controls">
          <label htmlFor="dataset-select">Dataset</label>
          <select id="dataset-select" value={selectedId} onChange={(event) => { setSelectedId(event.target.value); setResult(null); setError(""); }}>
            <option value="">Select a dataset…</option>
            {datasets.map((item) => <option key={item.dataset_id} value={item.dataset_id}>{item.filename} · {item.sheets.length} table(s)</option>)}
          </select>
          {selectedId && <button className="secondary danger" type="button" onClick={removeDataset} disabled={busy}>Delete dataset</button>}
        </div> : <p className="empty-state">No datasets yet. Upload a CSV or .xlsx workbook to begin.</p>}
        {selected && <div className="schema-grid">{selected.sheets.map((sheet) => <article className="schema-card" key={sheet.table_name}>
          <div className="schema-title"><h3>{sheet.original_name}</h3><span>{sheet.rows.toLocaleString()} rows</span></div>
          <code>{sheet.table_name}</code>
          <div className="columns-list">{sheet.columns.map((column) => <span className="column-chip" key={column.name}>{column.original_name}<small>{column.type}</small></span>)}</div>
          {sheet.warnings?.map((warning) => <p className="warning" key={warning.column}>{warning.column}: {warning.message}</p>)}
        </article>)}</div>}
      </section>

      <section className="panel" aria-labelledby="query-title">
        <div className="section-heading"><span className="step">03</span><div><h2 id="query-title">Ask a question</h2><p>Mock mode only supports a sample-row preview. Configure a local GGUF model for text-to-SQL.</p></div></div>
        <form className="query-form" onSubmit={ask}>
          <label htmlFor="question">Question</label>
          <div className="question-row"><input id="question" value={question} onChange={(event) => setQuestion(event.target.value)} placeholder="Show sample rows" maxLength={2000} disabled={!selectedId || busy} /><button type="submit" disabled={!selectedId || !question.trim() || busy}>Run query</button></div>
        </form>
        {result && <div className="results" aria-live="polite">
          <div className="result-heading"><h3>Results</h3><span className={`mode-pill ${result.mode}`}>{result.mode === "mock" ? "MOCK MODE" : "LOCAL MODEL"}</span>{result.truncated && <span className="warning">Result truncated to the configured limit.</span>}</div>
          <details className="sql-details"><summary>View executed SQL</summary><pre>{result.sql}</pre></details>
          {chartData && <div className="chart-wrap"><Bar data={chartData} options={{ responsive: true, plugins: { legend: { display: false } } }} /></div>}
          {result.rows.length ? <div className="table-wrap"><table><thead><tr>{result.columns.map((column) => <th key={column}>{column}</th>)}</tr></thead><tbody>{result.rows.map((row, index) => <tr key={index}>{result.columns.map((column) => <td key={column}>{formatCell(row[column])}</td>)}</tr>)}</tbody></table></div> : <p className="empty-state">The query returned no rows.</p>}
          <p className="row-count">Showing {result.rows.length} row{result.rows.length === 1 ? "" : "s"}</p>
        </div>}
      </section>
      <footer>AI Data Agent · Local demo · Do not expose this service to an untrusted network without authentication.</footer>
    </main>
  );
}

export default App;
