import { Button, Text } from '@mantine/core';
import { useMutation } from '@tanstack/react-query';
import { useDeferredValue, useRef, useState } from 'react';
import { errorText, musicClient, type EngineView, type MusicProject, type MusicRequest, type MusicSong, type SongFilter } from './api/musicClient';
import { NoteIcon } from './icons';
import { FileList } from './FileList';
import { Player } from './Player';
import { RequestList } from './RequestList';
import { SongArt } from './SongArt';
import { StorageLine } from './StorageLine';
import { UploadForm } from './UploadForm';
import { newFormKey, sampleClock, sizeText } from './musicText';
import { useProjects, useRefresh, useSongs } from './useMusic';

type Shelf = { kind: 'all' | 'favourites' | 'bin' } | { kind: 'project'; id: string };

const filterOf = (shelf: Shelf, search: string): SongFilter => ({
  search: search.trim(), favourites: shelf.kind === 'favourites', binned: shelf.kind === 'bin', project_id: shelf.kind === 'project' ? shelf.id : '',
});

function SongRow({ song, onOpen }: { song: MusicSong; onOpen: (id: string) => void }) {
  const refresh = useRefresh();
  const change = useMutation({ mutationFn: (values: Parameters<typeof musicClient.changeSong>[1]) => musicClient.changeSong(song.id, values), onSettled: refresh });
  const remove = useMutation({ mutationFn: () => musicClient.deleteSong(song.id), onSettled: refresh });
  const forever = () => {
    if (window.confirm(`Delete “${song.title}” forever? Its ${song.versions === 1 ? 'one version' : `${song.versions} versions`} and its takes are removed from the disk. This frees about ${sizeText(song.audio_bytes)} and can’t be undone.`)) remove.mutate();
  };
  const error = change.error ?? remove.error;
  return (
    <li className="music-song" aria-label={song.title}>
      <div className="music-song-head">
        <SongArt id={song.id} />
        <button type="button" className="music-song-open" onClick={() => onOpen(song.id)}>
          <b>{song.title}</b>
          <small>{[song.audio_url ? '' : sampleClock(song.length_samples), song.versions === 1 ? '1 version' : `${song.versions} versions`, sizeText(song.audio_bytes), song.style].filter(Boolean).join(' · ')}</small>
        </button>
        {song.binned ? (
          <span className="music-take-actions">
            <Button size="compact-sm" variant="light" loading={change.isPending} onClick={() => change.mutate({ binned: false })}>Put back</Button>
            <Button size="compact-sm" variant="subtle" color="red" loading={remove.isPending} onClick={forever}>Delete forever</Button>
          </span>
        ) : (
          <span className="music-take-actions">
            <button type="button" className="music-star" aria-pressed={song.favourite} aria-label={`Favourite: ${song.title}`} onClick={() => change.mutate({ favourite: !song.favourite })}>{song.favourite ? '★' : '☆'}</button>
            <Button size="compact-sm" variant="subtle" loading={change.isPending} onClick={() => change.mutate({ binned: true })}>Move to the bin</Button>
          </span>
        )}
      </div>
      {song.audio_url ? <Player what={song.title} src={song.audio_url} samples={song.length_samples} /> : null}
      {error ? <Text size="xs" role="alert">{errorText(error)}</Text> : null}
    </li>
  );
}

function ProjectBar({ project, onGone }: { project: MusicProject; onGone: () => void }) {
  const refresh = useRefresh();
  const [name, setName] = useState(project.name);
  const rename = useMutation({ mutationFn: () => musicClient.renameProject(project.id, name.trim()), onSettled: refresh });
  const remove = useMutation({ mutationFn: () => musicClient.deleteProject(project.id), onSuccess: () => { onGone(); refresh(); } });
  const backUp = useMutation({ mutationFn: () => musicClient.backUp({ form_key: newFormKey(), project_id: project.id }), onSettled: refresh });
  const error = rename.error ?? remove.error ?? backUp.error;
  return (
    <div className="music-project-bar">
      <form className="music-actions" onSubmit={(event) => { event.preventDefault(); rename.mutate(); }}>
        <input aria-label="Project name" value={name} maxLength={200} onChange={(event) => setName(event.currentTarget.value)} />
        <Button type="submit" size="compact-sm" variant="light" loading={rename.isPending} disabled={!name.trim() || name.trim() === project.name}>Rename</Button>
        <Button size="compact-sm" variant="light" loading={backUp.isPending} onClick={() => backUp.mutate()}>Back up the project</Button>
        <Button size="compact-sm" variant="subtle" loading={remove.isPending} onClick={() => { if (window.confirm(`Remove the project “${project.name}”? Its songs stay in the library.`)) remove.mutate(); }}>Remove the project</Button>
      </form>
      <Text size="xs" className="music-quiet">A backup is one file with every song, version, lyric and prompt of the project, and the records of who confirmed the rights to uploads. Songs in the bin are left out.</Text>
      {error ? <Text size="xs" role="alert">{errorText(error)}</Text> : null}
    </div>
  );
}

function RestoreButton() {
  const refresh = useRefresh();
  const picker = useRef<HTMLInputElement>(null);
  const restore = useMutation({ mutationFn: (file: File) => musicClient.restore(file, newFormKey()), onSettled: refresh });
  return (
    <>
      <input ref={picker} type="file" accept=".zip" hidden aria-label="Backup file" onChange={(event) => {
        const file = event.currentTarget.files?.[0];
        event.currentTarget.value = '';
        if (file) restore.mutate(file);
      }} />
      <Button size="sm" variant="subtle" loading={restore.isPending} onClick={() => picker.current?.click()}>Restore a backup</Button>
      {restore.error ? <Text size="xs" role="alert">{errorText(restore.error)}</Text> : null}
    </>
  );
}

/** Every kept song, by project, with what they use on the disk and the files made from them. */
export function Library({ engine, uploads, onOpen }: { engine: EngineView | undefined; uploads: MusicRequest[]; onOpen: (songId: string) => void }) {
  const refresh = useRefresh();
  const [shelf, setShelf] = useState<Shelf>({ kind: 'all' });
  const [search, setSearch] = useState('');
  const [newProject, setNewProject] = useState('');
  const [uploading, setUploading] = useState(false);
  const projects = useProjects();
  const songs = useSongs(filterOf(shelf, useDeferredValue(search)));
  const create = useMutation({
    mutationFn: () => musicClient.createProject(newProject.trim()),
    onSuccess: (made) => { setNewProject(''); setShelf({ kind: 'project', id: made.id }); refresh(); },
  });
  const project = shelf.kind === 'project' ? projects.data?.find((each) => each.id === shelf.id) : undefined;
  const found = songs.data?.pages.flatMap((page) => page.items) ?? [];
  const shelves: Array<{ label: string; shelf: Shelf }> = [
    { label: 'All songs', shelf: { kind: 'all' } }, { label: 'Favourites', shelf: { kind: 'favourites' } },
    ...(projects.data ?? []).map((each) => ({ label: `${each.name} (${each.songs})`, shelf: { kind: 'project' as const, id: each.id } })),
    { label: 'Bin', shelf: { kind: 'bin' } },
  ];
  const chosen = (each: Shelf) => each.kind === shelf.kind && (each.kind !== 'project' || (shelf.kind === 'project' && each.id === shelf.id));
  return (
    <div className="music-library">
      <nav className="music-shelves" aria-label="Shelves">
        {shelves.map((each) => <button key={each.shelf.kind === 'project' ? each.shelf.id : each.shelf.kind} type="button" aria-current={chosen(each.shelf) ? 'true' : undefined} onClick={() => setShelf(each.shelf)}>{each.label}</button>)}
        <form className="music-new-project" onSubmit={(event) => { event.preventDefault(); if (newProject.trim()) create.mutate(); }}>
          <input aria-label="New project" placeholder="New project" value={newProject} maxLength={200} onChange={(event) => setNewProject(event.currentTarget.value)} />
          <Button type="submit" size="compact-sm" variant="light" loading={create.isPending} disabled={!newProject.trim()}>Add</Button>
        </form>
        {create.error || projects.error ? <Text size="xs" role="alert">{errorText(create.error ?? projects.error)}</Text> : null}
      </nav>
      <section className="music-songs" aria-label="Songs">
        <div className="music-toolbar">
          <input type="search" aria-label="Search songs" placeholder="Search titles, styles and lyrics" value={search} maxLength={200} onChange={(event) => setSearch(event.currentTarget.value)} />
          <Button size="sm" variant="light" aria-expanded={uploading} disabled={!engine} onClick={() => setUploading(!uploading)}>Upload a recording</Button>
          <RestoreButton />
        </div>
        {uploading && engine ? <UploadForm key={project?.id} engine={engine} projects={projects.data ?? []} projectId={project?.id ?? ''} onDone={() => setUploading(false)} /> : null}
        {uploads.length ? <RequestList requests={uploads} empty="" onOpenSong={onOpen} /> : null}
        {project ? <ProjectBar key={`${project.id} ${project.name}`} project={project} onGone={() => setShelf({ kind: 'all' })} /> : null}
        {songs.error ? <Text size="sm" role="alert">{errorText(songs.error)}</Text> : null}
        {songs.data && !found.length ? <div className="music-empty"><NoteIcon /><Text size="sm">{search.trim() ? 'No song matches.' : shelf.kind === 'bin' ? 'The bin is empty.' : 'No songs here yet. Keep a take and it appears here.'}</Text></div> : null}
        <ul className="music-song-list">{found.map((song) => <SongRow key={song.id} song={song} onOpen={onOpen} />)}</ul>
        {songs.hasNextPage ? <Button size="compact-sm" variant="light" loading={songs.isFetchingNextPage} onClick={() => void songs.fetchNextPage()}>Show more</Button> : null}
        <FileList onProject={(id) => setShelf({ kind: 'project', id })} />
        <StorageLine />
      </section>
    </div>
  );
}
