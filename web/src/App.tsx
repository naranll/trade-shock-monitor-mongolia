import { useEffect, useState } from 'react';
import { loadDashboard, type Dashboard } from './data/load';
import { unitText } from './data/format';
import { TitleBar } from './components/TitleBar';
import { SummaryPanel } from './components/SummaryPanel';
import { AimagMap } from './components/AimagMap';
import { ForecastPanel } from './components/ForecastPanel';
import { TimelinePanel } from './components/TimelinePanel';
import { SourcesFooter } from './components/SourcesFooter';

export function App() {
  const [data, setData] = useState<Dashboard | null>(null);
  const [error, setError] = useState<string | null>(null);
  /** The selected unit; null means the national view. */
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [expanded, setExpanded] = useState(false);

  useEffect(() => {
    loadDashboard().then(setData, (e: Error) => setError(e.message));
  }, []);

  if (error) {
    return (
      <p className="status" role="alert">
        The data could not be loaded: {error}
      </p>
    );
  }
  if (!data) {
    return (
      <p className="status" role="status">
        Loading data…
      </p>
    );
  }

  const shown = data.units.find((u) => u.id === selectedId) ?? data.national;

  return (
    <>
      <div className="frame">
        <TitleBar meta={data.forecast.metadata} />
        <p className="sr-only" aria-live="polite">
          Showing {shown.name_en}
        </p>
        <main className={expanded ? 'dashboard expanded' : 'dashboard'}>
          {/* map first in the document: on a narrow screen it is shown first */}
          <AimagMap
            map={data.map}
            units={data.units}
            month={data.national.summary.last_month}
            priceUnit={unitText(data.forecast.metadata.good.unit)}
            goodName={data.forecast.metadata.good.name_en}
            selectedId={selectedId}
            onSelect={setSelectedId}
          />
          <SummaryPanel
            meta={data.forecast.metadata}
            shown={shown}
            units={data.units}
            onSelect={setSelectedId}
            onCollapse={() => setExpanded(false)}
          />
          <ForecastPanel
            file={data.forecast}
            shown={shown}
            units={data.units}
            expanded={expanded}
            onToggle={() => setExpanded((on) => !on)}
            onSelect={setSelectedId}
          />
          <TimelinePanel
            meta={data.forecast.metadata}
            national={data.national}
            events={data.events.events}
            textStatus={data.events.text_status}
            card={data.events.card}
          />
        </main>
      </div>
      <SourcesFooter />
    </>
  );
}
