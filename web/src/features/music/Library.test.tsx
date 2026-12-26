import { fireEvent, screen, waitFor, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { renderMusic, song, stubGateway, version } from './testing';
import { versionTree } from './versions';

beforeEach(() => { localStorage.clear(); window.history.replaceState(null, '', '/music?open=library'); });
afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks(); window.history.replaceState(null, '', '/'); });

const page = (items: unknown[], next: string | null = null) => ({ items, next_cursor: next, has_more: Boolean(next) });

describe('The library', () => {
  it('searches, loads more, and opens a song', async () => {
    const asked: string[] = [];
    stubGateway({
      'GET /api/music/songs': ({ query }) => {
        asked.push(query.toString());
        return query.get('cursor') ? page([song({ id: 'song:2', title: 'Second' })]) : page([song()], 'more');
      },
      'GET /api/music/songs/song:1': () => ({ song: song(), versions: [version(1)] }),
    });
    renderMusic();
    await screen.findByRole('listitem', { name: 'Leaving Home' });
    fireEvent.click(screen.getByRole('button', { name: 'Show more' }));
    await screen.findByRole('listitem', { name: 'Second' });
    fireEvent.change(screen.getByLabelText('Search songs'), { target: { value: 'mill' } });
    await waitFor(() => expect(asked.some((query) => query.includes('search=mill'))).toBe(true));
    fireEvent.click(within(await screen.findByRole('listitem', { name: 'Leaving Home' })).getByRole('button', { name: /Leaving Home.*2 versions/ }));
    await screen.findByRole('article', { name: 'Leaving Home' });
    expect(window.location.search).toBe('?open=song%3A1');
  });

  it('deletes forever only from the bin, after saying how much it frees', async () => {
    let songs = [song({ binned: true, audio_bytes: 120_000_000 })];
    const sent = stubGateway({
      'GET /api/music/songs': ({ query }) => page(query.get('binned') === 'true' ? songs : []),
      'DELETE /api/music/songs/song:1': () => { songs = []; return { freed_bytes: 120_000_000 }; },
    });
    const ask = vi.spyOn(window, 'confirm').mockReturnValueOnce(false).mockReturnValue(true);
    renderMusic();
    fireEvent.click(await screen.findByRole('button', { name: 'Bin' }));
    const forever = await screen.findByRole('button', { name: 'Delete forever' });
    fireEvent.click(forever);
    expect(ask.mock.calls[0]?.[0]).toContain('120 MB');
    expect(sent).toHaveLength(0);
    fireEvent.click(forever);
    expect(await screen.findByText('The bin is empty.')).toBeInTheDocument();
  });

  it('backs a project up and restores one from a file', async () => {
    let files: unknown[] = [];
    const file = (values: Record<string, unknown>) => ({
      id: 'export:1', kind: 'backup', version_id: null, project_id: 'project:1', state: 'ready', progress: 1, message: '',
      file_name: 'Album.zip', byte_size: 5_000_000, download_url: '/api/music/exports/export:1/file', created_at: '2026-12-25T10:00:00Z', ...values,
    });
    const sent = stubGateway({
      'GET /api/music/projects': () => ({ projects: [{ id: 'project:1', name: 'Album', songs: 1, created_at: '2026-12-25T10:00:00Z' }] }),
      'GET /api/music/exports': () => ({ exports: files }),
      'POST /api/music/backups': () => { files = [file({})]; return Response.json(files[0], { status: 202 }); },
      'POST /api/music/backups/restore': () => { files = [file({ id: 'export:2', kind: 'restore', download_url: null })]; return Response.json(files[0], { status: 202 }); },
    });
    renderMusic();
    fireEvent.click(await screen.findByRole('button', { name: 'Album (1)' }));
    fireEvent.click(await screen.findByRole('button', { name: 'Back up the project' }));
    expect(await screen.findByRole('button', { name: 'Save' })).toBeInTheDocument();
    expect(sent[0]?.body).toMatchObject({ project_id: 'project:1' });
    fireEvent.click(screen.getByRole('button', { name: 'All songs' }));
    fireEvent.change(screen.getByLabelText('Backup file'), { target: { files: [new File(['zip'], 'Album.zip')] } });
    fireEvent.click(await screen.findByRole('button', { name: 'Open the project' }));
    expect(sent[1]?.query.get('file_name')).toBe('Album.zip');
    expect(await screen.findByLabelText('Project name')).toHaveValue('Album');
  });
});

describe('A song', () => {
  beforeEach(() => window.history.replaceState(null, '', '/music?open=song%3A1'));

  it('shows its versions as a tree, and makes another one current', async () => {
    let current = 'version:3';
    const versions = [version(1), version(2, { kind: 'redo', parent_version_id: 'version:1' }), version(3, { kind: 'trim', parent_version_id: 'version:1' })];
    const sent = stubGateway({
      'GET /api/music/songs/song:1': () => ({ song: song({ current_version_id: current }), versions }),
      'PATCH /api/music/songs/song:1': ({ body }) => { current = String(body.current_version_id); return { song: song({ current_version_id: current }), versions }; },
    });
    renderMusic();
    const second = await screen.findByRole('listitem', { name: 'Version 2' });
    expect(within(second).getByText(/Redo, from version 1/)).toBeInTheDocument();
    expect(within(screen.getByRole('listitem', { name: 'Version 3' })).queryByRole('button', { name: 'Delete' })).toBeNull();
    fireEvent.click(within(second).getByRole('button', { name: 'Make current' }));
    expect(await within(second).findByText('Current')).toBeInTheDocument();
    expect(sent[0]?.body).toEqual({ current_version_id: 'version:2' });
  });

  it('exports a version in the chosen format', async () => {
    const sent = stubGateway({
      'GET /api/music/songs/song:1': () => ({ song: song(), versions: [version(1)] }),
      'POST /api/music/exports': () => new Response('{}', { status: 202, headers: { 'Content-Type': 'application/json' } }),
    });
    renderMusic();
    fireEvent.click(await screen.findByRole('button', { name: 'Export' }));
    fireEvent.change(screen.getByLabelText('Format'), { target: { value: 'mp3' } });
    fireEvent.click(screen.getByRole('button', { name: 'Write the file' }));
    expect(await screen.findByText('It appears under Files when it is ready.')).toBeInTheDocument();
    expect(sent[0]?.body).toMatchObject({ version_id: 'version:1', format: 'mp3', loudness: 'none' });
  });

  it('lists a version under the one it came from', () => {
    const list = versionTree([version(3, { parent_version_id: 'version:1' }), version(1), version(2), version(4, { parent_version_id: 'version:3' })] as never);
    expect(list.map(({ version: each, depth }) => [each.number, depth])).toEqual([[1, 0], [3, 1], [4, 2], [2, 0]]);
  });
});
