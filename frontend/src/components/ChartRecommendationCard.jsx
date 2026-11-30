import { useState } from "react";
import { CircleAlert, LoaderCircle, Sparkles } from "lucide-react";
import ChartView from "./ChartView";
import { postChartRecommendation } from "../services/api";

export default function ChartRecommendationCard({ answer, sources, apiData }) {
  const [requested, setRequested] = useState(false);
  const [dismissed, setDismissed] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [recommendation, setRecommendation] = useState(null);
  const [selected, setSelected] = useState(null);

  async function handleYes() {
    setRequested(true);
    setLoading(true);
    setError("");
    try {
      setRecommendation(await postChartRecommendation(answer, sources, apiData));
    } catch (requestError) {
      setError(requestError.message || "Chart suggestions are unavailable right now. Please try again.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <section className="panel chart-recommendation" aria-label="Chart recommendation">
      <div className="chart-recommendation-heading">
        <Sparkles aria-hidden="true" size={17} />
        <strong>Do you want to create a graph or chart?</strong>
      </div>
      {!requested && !dismissed && (
        <div className="chart-choice-actions">
          <button type="button" className="graph-button" onClick={handleYes}>Yes</button>
          <button type="button" className="graph-button graph-button-secondary" onClick={() => setDismissed(true)}>No</button>
        </div>
      )}
      {dismissed && <p className="chart-description">No chart requested.</p>}
      {loading && <p className="chart-description"><LoaderCircle className="spinning-icon" aria-hidden="true" size={15} /> Checking the retrieved data for chartable values.</p>}
      {error && <p className="chart-recommendation-error" role="alert"><CircleAlert aria-hidden="true" size={15} />{error}</p>}
      {error && !loading && <button type="button" className="graph-button chart-retry-button" onClick={handleYes}>Try again</button>}
      {recommendation?.message && <p className="chart-description">{recommendation.message}</p>}
      {recommendation?.warning && <p className="chart-recommendation-error" role="alert"><CircleAlert aria-hidden="true" size={15} />{recommendation.warning}</p>}
      {recommendation?.recommendations?.length > 0 && (
        <div className="graph-buttons" aria-label="Recommended chart types">
          {recommendation.recommendations.map((item) => (
            <button type="button" className="graph-button" key={item.chart_type} onClick={() => setSelected(item)}>
              {item.title || `${item.chart_type} chart`} <span>{item.reason}</span>
            </button>
          ))}
        </div>
      )}
      {selected && recommendation?.data && (
        <ChartView
          title={selected.title || `${selected.chart_type} chart`}
          data={{ ...recommendation.data, chart_type: selected.chart_type, why: selected.reason }}
        />
      )}
    </section>
  );
}
