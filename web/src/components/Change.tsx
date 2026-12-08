/** A percentage change with its arrow, sign and a word for screen readers: never colour alone. */
import { ARROW, DIRECTION_WORD, direction, percentChange } from '../data/format';

export function Change({ value }: { value: number }) {
  const way = direction(value);
  return (
    <>
      <span className={`arrow arrow-${way}`} aria-hidden="true">
        {ARROW[way]}
      </span>{' '}
      {percentChange(value)}
      <span className="sr-only"> ({DIRECTION_WORD[way]})</span>
    </>
  );
}
