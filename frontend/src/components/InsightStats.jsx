export default function InsightStats({ insights }) {
  const stats = Array.isArray(insights?.stats) ? insights.stats : [];
  const notes = Array.isArray(insights?.notes) ? insights.notes : [];
  if (!stats.length && !notes.length) return null;
  return (
    <section className="insight-summary" aria-label="Computed statistics">
      {stats.length > 0 && (
        <div className="insight-stats">
          {stats.map((stat) => (
            <div className="insight-stat" key={stat.id}>
              <span>{stat.label}</span>
              <strong>{stat.value}{stat.unit ? ` ${stat.unit}` : ""}</strong>
              {stat.estimated && <small>Estimate</small>}
            </div>
          ))}
        </div>
      )}
      <p className="insight-note">
        Metrics are derived from this search&apos;s returned sources and provider responses; no values are randomized or fabricated.
      </p>
      {notes.map((note) => <p className="insight-note" key={note}>{note}</p>)}
    </section>
  );
}
