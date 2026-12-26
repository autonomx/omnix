import { Button, Text } from '@mantine/core';
import type { DraftPart } from './createForm';
import type { SongDrafting } from './useSongDraft';

/** The button that has the chat model write one part of the form, and how that is going. */
export function DraftActions({ part, label, idea, drafts }: { part: DraftPart; label: string; idea: string; drafts: SongDrafting }) {
  const problem = drafts.problem(part);
  return (
    <>
      <div className="music-actions">
        {drafts.drafting(part) ? (
          <>
            <Text size="sm" role="status">{!drafts.making ? 'Waiting for the chat model…' : part === 'lyrics' ? 'Writing the lyrics…' : 'Writing the song…'}</Text>
            <Button size="compact-sm" variant="subtle" onClick={drafts.cancel}>Cancel</Button>
          </>
        ) : <Button size="compact-sm" variant="light" loading={drafts.asking(part)} disabled={drafts.busy || idea.trim().length < 3} onClick={() => drafts.ask(part)}>{label}</Button>}
        {drafts.canPutBack(part) ? <Button size="compact-sm" variant="subtle" onClick={drafts.putBack}>Put back what I had</Button> : null}
      </div>
      {problem ? <Text size="xs" role="alert">{problem}</Text> : null}
    </>
  );
}
