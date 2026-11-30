import { Component, lazy, Suspense } from "react";

const Plot = lazy(() => import("react-plotly.js"));

const chartTypes = new Set(["bar", "line", "area", "pie", "scatter", "histogram"]);

class PlotErrorBoundary extends Component {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  render() {
    if (this.state.failed) return <div className="visualization-loading">This chart could not render. Other results are still available.</div>;
    return this.props.children;
  }
}

export default function ChartView({ title, data }) {
  const labels = Array.isArray(data?.labels) ? data.labels : [];
  const rawValues = Array.isArray(data?.values) ? data.values : [];
  const values = rawValues.map(Number);
  const chartType = chartTypes.has(data?.chart_type) ? data.chart_type : "line";
  const valid = values.length > 0
    && (chartType === "histogram" || labels.length === values.length)
    && !rawValues.some((value) => value === null || value === undefined || value === "")
    && values.every(Number.isFinite)
    && (chartType !== "scatter" || (
      Array.isArray(data?.x_values)
      && data.x_values.length === values.length
      && data.x_values.every((value) => Number.isFinite(Number(value)))
    ));

  if (!valid) {
    return (
      <section className="panel chart-panel chart-empty" aria-label={title}>
        <div className="section-heading">
          <div><span className="section-kicker">Computed data</span><h2>{title}</h2></div>
        </div>
        <p>No chartable values were returned for this result.</p>
      </section>
    );
  }

  const trace = chartType === "pie"
    ? { type: "pie", labels, values, hovertemplate: "%{label}: %{value}<extra></extra>" }
    : chartType === "histogram"
      ? { type: "histogram", x: values, marker: { color: "#bd7d3f" }, hovertemplate: "%{x}<extra></extra>" }
      : chartType === "bar"
        ? { type: "bar", x: labels, y: values, marker: { color: "#bd7d3f" }, hovertemplate: "%{x}: %{y}<extra></extra>" }
        : chartType === "scatter"
          ? {
            type: "scatter",
            mode: "markers",
            x: data.x_values.map(Number),
            y: values,
            text: labels,
            marker: { color: "#bd7d3f", size: 9 },
            hovertemplate: "%{text}<br>%{x}, %{y}<extra></extra>",
          }
          : {
            type: "scatter",
            mode: "lines+markers",
            x: labels,
            y: values,
            line: { color: "#bd7d3f", width: 3, shape: "spline" },
            marker: { color: "#edc48c", size: 7 },
            fill: chartType === "area" ? "tozeroy" : "none",
            fillcolor: "rgba(189, 125, 63, 0.18)",
            hovertemplate: "%{x}: %{y}<extra></extra>",
          };

  const layout = {
    autosize: true,
    height: 300,
    margin: { t: 20, r: 18, b: 55, l: 55 },
    paper_bgcolor: "transparent",
    plot_bgcolor: "transparent",
    font: { color: "#a1afa5", family: "Inter, Segoe UI, sans-serif", size: 11 },
    hoverlabel: { bgcolor: "#17211c", bordercolor: "#526158", font: { color: "#edf2ec" } },
    hovermode: chartType === "pie" || chartType === "histogram" ? "closest" : "x unified",
    showlegend: chartType === "pie",
    xaxis: chartType === "pie" || chartType === "histogram"
      ? undefined
      : { title: data?.x_label || undefined, gridcolor: "#202b25", zerolinecolor: "#29362f" },
    yaxis: chartType === "pie" || chartType === "histogram"
      ? undefined
      : { title: data?.y_label || data?.unit || undefined, gridcolor: "#202b25", zerolinecolor: "#29362f" },
  };
  const filename = title.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") || "auralytix-chart";

  return (
    <section className="panel chart-panel" aria-label={title}>
      <div className="section-heading">
        <div><span className="section-kicker">Returned data</span><h2>{title}</h2></div>
      </div>
      {data?.why && <p className="chart-description">{data.why}</p>}
      <div className="chart-canvas">
        <PlotErrorBoundary>
          <Suspense fallback={<div className="visualization-loading">Loading chart</div>}>
            <Plot
              data={[trace]}
              layout={layout}
              config={{
                responsive: true,
                displaylogo: false,
                toImageButtonOptions: { format: "png", filename },
              }}
              useResizeHandler
              style={{ width: "100%", height: "100%" }}
            />
          </Suspense>
        </PlotErrorBoundary>
      </div>
      {chartType !== "histogram" && (
        <details className="chart-table">
          <summary>Show data table</summary>
          <div className="table-scroll">
            <table>
              <caption>{title} values{data?.unit ? ` in ${data.unit}` : ""}</caption>
              <thead><tr><th scope="col">Label</th><th scope="col">Value{data?.unit ? ` (${data.unit})` : ""}</th></tr></thead>
              <tbody>{labels.map((label, index) => <tr key={`${label}-${index}`}><th scope="row">{label}</th><td>{values[index]}</td></tr>)}</tbody>
            </table>
          </div>
        </details>
      )}
      {data?.method && <p className="chart-method">Method: {data.method}{data.estimated ? " (Estimate)" : ""}</p>}
    </section>
  );
}
