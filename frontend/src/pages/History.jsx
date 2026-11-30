import { useCallback, useEffect, useState } from "react";
import { ArrowUpRight, Clock3, LoaderCircle, Search, Trash2 } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import Navbar from "../components/Navbar";
import SiteFooter from "../components/SiteFooter";
import { deleteHistoryItem, getHistory, getHistoryItem } from "../services/api";

export default function History() {
  const [items, setItems] = useState([]);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const navigate = useNavigate();

  const load = useCallback(() => {
    setLoading(true);
    getHistory({ search }).then((payload) => setItems(payload.items || [])).finally(() => setLoading(false));
  }, [search]);
  useEffect(() => { load(); }, [load]);

  async function openItem(id) {
    const item = await getHistoryItem(id);
    navigate("/", { state: { history_plan: item.plan, result: { query: item.query, modality: item.modality, plan: item.plan, dashboard_data: {}, answer: item.plan?.intent?.task || "Stored dashboard plan" } } });
  }

  async function removeItem(id) {
    await deleteHistoryItem(id);
    setItems((current) => current.filter((item) => item.id !== id));
  }

  return (
    <div className="site-shell">
      <Navbar />
      <main className="dashboard-main history-main">
        <header className="page-heading">
          <div className="eyebrow"><span className="eyebrow-line" />ARCHIVE / QUERY HISTORY</div>
          <h1>Return to a previous brief.</h1>
          <p>Stored dashboards reopen locally from their validated plan. No external providers are called.</p>
        </header>
        <section className="panel history-panel">
          <label className="history-search">
            <Search size={16} aria-hidden="true" />
            <input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search your questions" />
          </label>
          {loading ? <div className="empty-state"><LoaderCircle className="spinning-icon" size={24} />Loading history</div> : items.length === 0 ? (
            <div className="empty-state"><Clock3 size={24} /><h2>No saved queries yet</h2><p>Your validated dashboards will appear here.</p><Link className="text-link" to="/">Start a research query <ArrowUpRight size={14} /></Link></div>
          ) : (
            <div className="history-list">{items.map((item) => (
              <article className="history-row" key={item.id}>
                <button type="button" className="history-open" onClick={() => openItem(item.id)}>
                  <strong>{item.query}</strong>
                  <span>{item.intent} · {new Date(Number(item.timestamp) * 1000).toLocaleString()}</span>
                </button>
                <button type="button" className="history-delete" onClick={() => removeItem(item.id)} aria-label={"Delete " + item.query}><Trash2 size={16} /></button>
              </article>
            ))}</div>
          )}
        </section>
      </main>
      <SiteFooter />
    </div>
  );
}
