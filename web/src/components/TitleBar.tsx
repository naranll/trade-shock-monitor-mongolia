import type { Metadata } from '../data/types';

export function TitleBar({ meta }: { meta: Metadata }) {
  return (
    <header className="title-bar">
      <h1>Mongolia Trade Shock Monitor</h1>
      <p className="as-of">
        Data as of <strong>{meta.forecast_origin}</strong>
      </p>
      {/* shown unless the file says plainly that it is not a sample */}
      {meta.is_fixture !== false && <p className="sample-tag">SAMPLE DATA: invented values</p>}
      <nav className="view-switch" aria-label="View">
        <button type="button" aria-current="page">
          Home
        </button>
        <button type="button" disabled>
          Partners (not built yet)
        </button>
      </nav>
    </header>
  );
}
