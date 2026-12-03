/**
 * The story's own record of its cast and world (ST-8): where each character stands now, and the places, things
 * and facts the story established. The story writes it as it goes; the writer corrects, pins or removes an
 * entry, which is kept on the run's newest page, so undo and branches keep their own record.
 */
import { useState } from 'react';
import type { StoryChange, StoryCharacter, StoryCharacterState, StoryFact, StoryProject, StoryStateEdit } from './api/storyClient';
import { storyRun } from './storyRunModel';

/** Sends a correction; resolves to whether it took, so a form keeps the writer's text when it did not. */
export type StateEdit = (edit: StoryStateEdit) => Promise<boolean>;

/** The visible run's page numbers by page id, to say which page last changed an entry. */
export function runPageNumbers(project: StoryProject | null): Map<string, number> {
  return new Map(storyRun(project).map((step) => [step.page.id, step.number]));
}

function PageMark({ numbers, pageId }: { numbers: Map<string, number>; pageId: string | null | undefined }) {
  const number = pageId ? numbers.get(pageId) : undefined;
  return number ? <small>p. {number}</small> : null;
}

function StateForm({ busy, initialText, initialTitle, label, onCancel, onSubmit, textLabel }: {
  busy: boolean;
  initialText: string;
  /** A fact has a title; a character's line has none. */
  initialTitle?: string;
  label: string;
  onCancel: () => void;
  onSubmit: (text: string, title: string) => Promise<boolean>;
  textLabel: string;
}) {
  const [text, setText] = useState(initialText);
  const [title, setTitle] = useState(initialTitle ?? '');
  return (
    <form
      aria-label={label}
      className="storyteller-bible-form"
      onSubmit={(event) => {
        event.preventDefault();
        void onSubmit(text, title).then((saved) => { if (saved) onCancel(); });
      }}
    >
      {initialTitle !== undefined ? (
        <input aria-label="Fact title" maxLength={80} value={title} onChange={(event) => setTitle(event.currentTarget.value)} />
      ) : null}
      <textarea aria-label={textLabel} maxLength={300} rows={2} value={text} onChange={(event) => setText(event.currentTarget.value)} />
      <div>
        <button type="submit" disabled={busy || !text.trim() || (initialTitle !== undefined && !title.trim())}>{label}</button>
        <button type="button" onClick={onCancel}>Cancel</button>
      </div>
    </form>
  );
}

/** Where a character stands now, as the story recorded it, with the writer's corrections. */
export function CharacterNow({ busy, canEdit, character, entry, numbers, onEdit }: {
  busy: boolean;
  /** The story has a page to keep a correction on. */
  canEdit: boolean;
  character: StoryCharacter;
  entry: StoryCharacterState | undefined;
  numbers: Map<string, number>;
  onEdit: StateEdit;
}) {
  const [editing, setEditing] = useState(false);
  const name = character.name;
  if (editing) {
    return (
      <StateForm
        busy={busy}
        initialText={entry?.now ?? ''}
        label={`Save where ${name} stands`}
        onCancel={() => setEditing(false)}
        onSubmit={(text) => onEdit({ kind: 'character', id: character.id, text })}
        textLabel={`Where ${name} stands now`}
      />
    );
  }
  if (!entry) {
    return canEdit ? (
      <div className="storyteller-state-actions">
        <button type="button" disabled={busy} onClick={() => setEditing(true)}>Set where {name} stands</button>
      </div>
    ) : null;
  }
  return (
    <div className="storyteller-state-now">
      <p><em>Now</em> {entry.now} <PageMark numbers={numbers} pageId={entry.page_id} /></p>
      <div className="storyteller-state-actions">
        <button type="button" disabled={busy || !canEdit} onClick={() => setEditing(true)}>Edit where {name} stands</button>
        <button
          aria-pressed={entry.pinned}
          title="A pinned line is kept as it is until you change it"
          type="button"
          disabled={busy || !canEdit}
          onClick={() => void onEdit({ kind: 'character', id: character.id, pinned: !entry.pinned })}
        >
          Pin where {name} stands
        </button>
        <button
          type="button"
          disabled={busy || !canEdit}
          onClick={() => void onEdit({ kind: 'character', id: character.id, removed: true })}
        >
          Clear where {name} stands
        </button>
      </div>
    </div>
  );
}

/**
 * What the story itself established: places, things and facts. A pinned one is always sent to the model first and
 * kept as it is: the story's later changes to it are ignored.
 */
export function DiscoveredCard({ busy, facts, numbers, onEdit }: {
  busy: boolean;
  facts: StoryFact[];
  numbers: Map<string, number>;
  onEdit: StateEdit;
}) {
  const [editing, setEditing] = useState<string | null>(null);
  return (
    <section aria-label="Discovered in the story" className="storyteller-bible-card">
      <header><h3>Discovered in the story</h3><strong>{facts.length}</strong></header>
      {facts.length ? (
        <ul className="storyteller-bible-list">
          {facts.map((fact) => (editing === fact.id ? (
            <li key={fact.id}>
              <StateForm
                busy={busy}
                initialText={fact.text}
                initialTitle={fact.title}
                label={`Save ${fact.title}`}
                onCancel={() => setEditing(null)}
                onSubmit={(text, title) => onEdit({ kind: 'world', id: fact.id, text, title })}
                textLabel="Fact text"
              />
            </li>
          ) : (
            <li key={fact.id}>
              <div>
                <strong>{fact.title}</strong>
                {fact.pinned ? <em>Pinned</em> : null}
                <span>{fact.text} <PageMark numbers={numbers} pageId={fact.page_id} /></span>
              </div>
              <button type="button" disabled={busy} onClick={() => setEditing(fact.id)}>Edit {fact.title}</button>
              <button
                aria-pressed={fact.pinned}
                title="A pinned fact is always sent with the story and kept as it is"
                type="button"
                disabled={busy}
                onClick={() => void onEdit({ kind: 'world', id: fact.id, pinned: !fact.pinned })}
              >
                Pin {fact.title}
              </button>
              <button type="button" disabled={busy} onClick={() => void onEdit({ kind: 'world', id: fact.id, removed: true })}>
                Remove {fact.title}
              </button>
            </li>
          )))}
        </ul>
      ) : <p>Places, things and facts the story establishes as you play appear here.</p>}
    </section>
  );
}

/** What a page changed, as the story recorded it; the writer's own corrections are not listed. */
export function PageChanges({ number, project, changes }: { number: number; project: StoryProject | null; changes: StoryChange[] }) {
  const story = changes.filter((change) => change.by === 'story');
  if (!story.length) return null;
  const names = new Map((project?.characters ?? []).map((character) => [character.id, character.name]));
  return (
    <ul aria-label={`What changed on page ${number}`} className="story-page-changes">
      {story.map((change) => (
        <li key={`${change.kind}:${change.id}`}>
          <strong>{change.kind === 'character' ? names.get(change.id) ?? change.id : change.title}</strong> {change.text}
        </li>
      ))}
    </ul>
  );
}
