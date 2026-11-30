import { Component, Suspense, lazy } from "react";
import { CircleAlert } from "lucide-react";
import ChartView from "./ChartView";
import NewsCard from "./NewsCard";
import VideoEmbed from "./VideoEmbed";

const MapView = lazy(() => import("./MapView"));
const CurrentAffairsMap = lazy(() => import("./CurrentAffairsMap"));

class ComponentBoundary extends Component {
  state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  render() {
    if (this.state.failed) return <div className="component-error"><CircleAlert size={16} />This dashboard component could not render.</div>;
    return this.props.children;
  }
}

export default function DashboardRenderer({ plan, data = {} }) {
  if (!plan?.components?.length) return null;
  return <div className="result-stack plan-renderer">
    {plan.components.map((component) => (
      <ComponentBoundary key={component.component_id}>
        {component.type === "summary" && <section className="panel result-section"><span className="section-kicker">Validated dashboard</span><h2>{component.title}</h2><p className="answer-copy">{component.display_options?.text || data.answer || "Summary available in the stored plan."}</p></section>}
        {component.type === "chart" && (data.chart || component.display_options?.data) && <ChartView title={component.title} data={data.chart || component.display_options.data} />}
        {component.type === "map" && (data.map_center || component.display_options?.center) && <Suspense fallback={<div className="visualization-loading">Loading map</div>}><MapView center={data.map_center || component.display_options.center} /></Suspense>}
        {component.type === "affairs_map" && data.affairs_map && <Suspense fallback={<div className="visualization-loading">Loading current-affairs map</div>}><CurrentAffairsMap mapData={data.affairs_map} /></Suspense>}
        {component.type === "news_cards" && <section className="panel result-section"><h2>{component.title}</h2><div className="news-grid">{(data.articles || component.display_options?.items || []).map((article, index) => <NewsCard key={article.url || index} article={article} />)}</div></section>}
        {component.type === "video_embed" && <section className="panel result-section"><h2>{component.title}</h2><div className="video-grid">{(data.videos || component.display_options?.items || []).map((video, index) => <VideoEmbed key={video.url || index} video={video} />)}</div></section>}
      </ComponentBoundary>
    ))}
  </div>;
}
