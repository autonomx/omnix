import { Button, Text } from '@mantine/core';
import { useMutation } from '@tanstack/react-query';
import { errorText, musicClient, type MusicRequest, type MusicTake, type MusicVersion } from './api/musicClient';
import { NoteIcon } from './icons';
import { Player } from './Player';
import { SongArt } from './SongArt';
import { shiftOf, TakeInPlace } from './TakeInPlace';
import { isUnfinished, useRefresh } from './useMusic';

export const OPERATION_LABELS: Record<MusicRequest['operation'], string> = {
  create: 'New song', redo: 'Redo', continue: 'Continue', intro: 'Intro', cover: 'Cover', trim: 'Trim and fade', upload: 'Uploaded recording',
  analyze: 'Reading the recording', layers: 'Splitting into layers', mix: 'Mix',
};
/** Made once: another take would be the same. */
const MADE_ONCE: ReadonlyArray<MusicRequest['operation']> = ['analyze', 'upload', 'trim', 'layers', 'mix'];

function takeStatus(take: MusicTake): string {
  if (take.state === 'waiting') {
    const place = take.queue_place && take.queue_place > 1 ? ` Place ${take.queue_place} in the queue.` : '';
    return `${(take.stage || 'Waiting').replace(/\.$/, '')}.${place}`;
  }
  if (take.state === 'making') return take.stage || 'Being made';
  if (take.state === 'failed') return take.error_message || 'This take couldn’t be made.';
  if (take.state === 'cancelled') return 'Cancelled';
  if (take.state === 'expired') return 'Removed: nobody kept it.';
  return '';
}

function TakeCard({ request, take, source, onOpenSong }: { request: MusicRequest; take: MusicTake; source: MusicVersion | undefined; onOpenSong?: (songId: string) => void }) {
  const refresh = useRefresh();
  const keep = useMutation({ mutationFn: () => musicClient.keepTake(request.id, take.number), onSettled: refresh });
  const drop = useMutation({ mutationFn: () => musicClient.dropTake(request.id, take.number), onSettled: refresh });
  const name = `Take ${take.number}`;
  const error = keep.error ?? drop.error;
  const song = request.song_id;
  const reads = request.operation === 'analyze';
  const isEdit = request.operation === 'redo' || request.operation === 'continue' || request.operation === 'intro';
  return (
    <li className={`music-take ${take.state}`} aria-label={name}>
      <div className="music-take-head">
        <b>{name}</b>
        {take.state === 'ready' && reads ? <small>Open the song to use what the engine heard.</small>
          : take.state === 'ready' ? null : <small role="status">{takeStatus(take)}</small>}
        <span className="music-take-actions">
          {take.version_id ? <small className="music-tag">Kept</small> : null}
          {(take.version_id || (reads && take.state === 'ready')) && song && onOpenSong ? <Button size="compact-sm" variant="light" onClick={() => onOpenSong(song)}>Open the song</Button> : null}
          {take.state === 'ready' && !take.version_id && !reads ? <Button size="compact-sm" loading={keep.isPending} onClick={() => keep.mutate()} aria-label={`Keep take ${take.number}`}>Keep</Button> : null}
          {isUnfinished(take) || (take.state === 'ready' && !take.version_id)
            ? <Button size="compact-sm" variant="subtle" loading={drop.isPending} onClick={() => drop.mutate()} aria-label={`${isUnfinished(take) ? 'Cancel' : 'Throw away'} take ${take.number}`}>{isUnfinished(take) ? 'Cancel' : 'Throw away'}</Button>
            : null}
        </span>
      </div>
      {take.state === 'making' ? <progress aria-label={`${name} progress`} max={1} value={take.progress} /> : null}
      {take.audio_url ? <Player what={`take ${take.number}`} src={take.audio_url} samples={take.length_samples} /> : null}
      {isEdit && source ? <TakeInPlace take={take} source={source} shift={shiftOf(request)} /> : null}
      {keep.data?.became_current === false ? <Text size="xs" role="status">Kept as a version. The song’s current version is another one by now, and stays.</Text> : null}
      {error ? <Text size="xs" role="alert">{errorText(error)}</Text> : null}
    </li>
  );
}

function RequestCard({ request, source, onOpenSong }: { request: MusicRequest; source: MusicVersion | undefined; onOpenSong?: (songId: string) => void }) {
  const refresh = useRefresh();
  const shown = Math.max(0, ...request.takes.map((take) => take.number));
  const more = useMutation({ mutationFn: () => musicClient.twoMore(request.id, shown), onSettled: refresh });
  const now = useMutation({ mutationFn: () => musicClient.makeNow(request.id), onSettled: refresh });
  const dismiss = useMutation({ mutationFn: () => musicClient.dismiss(request.id), onSettled: refresh });
  const waits = request.takes.some((take) => take.state === 'waiting' && take.waits_for === 'quiet');
  // On the song's own page its name would only repeat the heading.
  const title = request.title || [OPERATION_LABELS[request.operation], onOpenSong ? request.song_title : ''].filter(Boolean).join(': ');
  const style = typeof request.inputs.style === 'string' ? request.inputs.style : '';
  const error = more.error ?? now.error ?? dismiss.error;
  return (
    <article className="music-request" aria-label={title}>
      <header className="music-request-head">
        <SongArt id={request.song_id ?? request.id} />
        <div><h4>{title}</h4>{style ? <small title={style}>{style}</small> : null}</div>
        <Button size="compact-sm" variant="subtle" loading={dismiss.isPending} onClick={() => dismiss.mutate()} title="Cancels what isn’t finished and throws away the takes you didn’t keep">Put away</Button>
      </header>
      <ul className="music-takes">{request.takes.map((take) => <TakeCard key={take.id} request={request} take={take} source={source} onOpenSong={onOpenSong} />)}</ul>
      <footer className="music-request-foot">
        {waits ? <Button size="compact-sm" variant="light" loading={now.isPending} onClick={() => now.mutate()} title="Doesn’t wait for the quiet minutes: chat replies come without a voice while the song is made">Make it now</Button> : null}
        {MADE_ONCE.includes(request.operation) ? null
          : <Button size="compact-sm" variant="light" loading={more.isPending} disabled={request.takes.some(isUnfinished)} onClick={() => more.mutate()}>Two more takes</Button>}
      </footer>
      {error ? <Text size="xs" role="alert">{errorText(error)}</Text> : null}
    </article>
  );
}

/** What was asked for and isn't settled: takes on their way, and takes to listen to. */
export function RequestList({ requests, error, empty, versions = [], onOpenSong }: { requests: MusicRequest[] | undefined; error?: unknown; empty: string; versions?: MusicVersion[]; onOpenSong?: (songId: string) => void }) {
  return (
    <section className="music-requests" aria-label="Takes">
      {error ? <Text size="sm" role="alert">{errorText(error)}</Text> : null}
      {requests && !requests.length && empty ? <div className="music-empty"><NoteIcon /><Text size="sm">{empty}</Text></div> : null}
      {(requests ?? []).map((request) => <RequestCard key={request.id} request={request} source={versions.find((version) => version.id === request.source_version_id)} onOpenSong={onOpenSong} />)}
    </section>
  );
}
