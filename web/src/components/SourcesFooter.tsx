/**
 * Where the data comes from and on what terms, as far as that is known. "To check" means the terms have not been
 * read: the page claims no right of reuse. The same facts, with links, are in the README.
 */
export function SourcesFooter() {
  return (
    <footer className="sources">
      <h2>Data sources and licences</h2>
      <ul>
        <li>National Statistics Office of Mongolia: monthly prices. Terms of reuse: to check.</li>
        <li>Bank of Mongolia: exchange rate, an input of the forecast. Terms of reuse: to check.</li>
        <li>FAO Food Price Index: CC BY 4.0; FAO's terms of use: to check. Used in the H5 test only, not in the forecast.</li>
        <li>
          Boundaries courtesy of geoBoundaries.org (OpenStreetMap, Wambacher): Open Data Commons Open Database License
          1.0. Coordinates rounded.
        </li>
        <li>data.mn: weekly prices. Nothing drawn here is computed from them. Terms of reuse: to check.</li>
      </ul>
    </footer>
  );
}
