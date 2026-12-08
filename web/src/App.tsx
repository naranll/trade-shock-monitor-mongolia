import { useEffect, useState } from 'react';
import { loadDashboard, type Dashboard } from './data/load';
import { unitText } from './data/format';
import { TitleBar } from './components/TitleBar';
import { SummaryPanel } from './components/SummaryPanel';
import { AimagMap } from './components/AimagMap';
import { ForecastPanel } from './components/ForecastPanel';
import { TimelinePanel } from './components/TimelinePanel';

export function App() {
  const [data, setData] = useState<Dashboard | null>(null);
  const [error, setError] = useState<string | null>(null);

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

  return (
    <div className="frame">
      <TitleBar meta={data.forecast.metadata} />
      <main className="dashboard">
        {/* map first in the document: on a narrow screen it is shown first */}
        <AimagMap
          map={data.map}
          units={data.units}
          month={data.national.summary.last_month}
          priceUnit={unitText(data.forecast.metadata.good.unit)}
          goodName={data.forecast.metadata.good.name_en}
        />
        <SummaryPanel meta={data.forecast.metadata} national={data.national} units={data.units} />
        <ForecastPanel file={data.forecast} national={data.national} />
        <TimelinePanel meta={data.forecast.metadata} national={data.national} events={data.events.events} />
      </main>
    </div>
  );
}
