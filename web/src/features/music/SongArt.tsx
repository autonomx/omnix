import { NoteIcon } from './icons';
import './SongArt.css';

const TONES = 6;

/** A song keeps its colours: they come from its id. */
function toneOf(id: string): number {
  let sum = 0;
  for (const letter of id) sum = (sum * 31 + letter.charCodeAt(0)) % 9_973;
  return sum % TONES;
}

/** A coloured tile that tells songs apart in a list. */
export function SongArt({ id, large = false }: { id: string; large?: boolean }) {
  return <span className={large ? 'song-art large' : 'song-art'} data-tone={toneOf(id)} aria-hidden="true"><NoteIcon /></span>;
}
