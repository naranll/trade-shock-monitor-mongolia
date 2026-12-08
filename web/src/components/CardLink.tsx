/** Each chart links to a card that says how it was made. The path comes from the data file. */
export function CardLink({ card, about }: { card?: string; about: string }) {
  if (!card) return <span className="card-link">No card for {about} yet</span>;
  return (
    <a className="card-link" href={import.meta.env.BASE_URL + card} target="_blank" rel="noopener">
      How this was made<span className="sr-only">: {about}</span> (card, new tab)
    </a>
  );
}
