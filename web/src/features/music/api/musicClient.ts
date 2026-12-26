import { ApiError } from '../../../api/errors';
import { unwrap } from '../../../api/http';
import { api } from './gateway';
import type { components } from './generated';

type Schemas = components['schemas'];
export type EngineView = Schemas['EngineView'];
export type MusicProject = Schemas['MusicProject'];
export type MusicRequest = Schemas['MusicRequest'];
export type MusicTake = Schemas['MusicTake'];
export type CreateSong = Schemas['CreateSong'];
export type DraftInput = Schemas['DraftInput'];
export type DraftView = Schemas['DraftView'];
export type SongDraft = Schemas['SongDraft'];

export const musicKeys = {
  all: ['feature', 'music'] as const,
  engine: ['feature', 'music', 'engine'] as const,
  storage: ['feature', 'music', 'storage'] as const,
  projects: ['feature', 'music', 'projects'] as const,
  songs: ['feature', 'music', 'songs'] as const,
  song: (id: string) => ['feature', 'music', 'song', id] as const,
  requests: ['feature', 'music', 'requests'] as const,
  draft: (id: string) => ['feature', 'music', 'draft', id] as const,
};

export const musicClient = {
  engine: () => unwrap(api.GET('/api/music/engine')),
  stopTheSong: () => unwrap(api.POST('/api/music/stop')),
  projects: async () => (await unwrap(api.GET('/api/music/projects'))).projects,
  requests: async (songId = '') => (await unwrap(api.GET('/api/music/requests', { params: { query: { song_id: songId } } }))).requests,
  submit: (body: CreateSong) => unwrap(api.POST('/api/music/requests', { body })),
  dismiss: (id: string) => unwrap(api.DELETE('/api/music/requests/{request_id}', { params: { path: { request_id: id } } })),
  twoMore: (id: string, shown: number) => unwrap(api.POST('/api/music/requests/{request_id}/takes', { params: { path: { request_id: id } }, body: { shown } })),
  makeNow: (id: string) => unwrap(api.POST('/api/music/requests/{request_id}/now', { params: { path: { request_id: id } } })),
  dropTake: (id: string, number: number) => unwrap(api.DELETE('/api/music/requests/{request_id}/takes/{number}', { params: { path: { request_id: id, number } } })),
  keepTake: (id: string, number: number) => unwrap(api.POST('/api/music/requests/{request_id}/takes/{number}/keep', { params: { path: { request_id: id, number } } })),
  startDraft: (body: DraftInput) => unwrap(api.POST('/api/music/lyrics', { body })),
  draft: (id: string) => unwrap(api.GET('/api/music/lyrics/{draft_id}', { params: { path: { draft_id: id } } })),
  cancelDraft: (id: string) => unwrap(api.DELETE('/api/music/lyrics/{draft_id}', { params: { path: { draft_id: id } } })),
};

/** What went wrong, in the backend's own words where it wrote some for the owner. */
export function errorText(error: unknown): string {
  if (!(error instanceof ApiError)) return error instanceof Error ? error.message : 'Something went wrong.';
  try {
    const detail = (JSON.parse(error.body) as { detail?: unknown }).detail;
    if (Array.isArray(detail)) {
      const first = detail[0] as { msg?: string; loc?: unknown[] } | undefined;
      if (first?.msg?.startsWith('Value error, ')) return first.msg.slice('Value error, '.length);
      if (first?.msg) return `${first.loc?.at(-1) ?? 'Input'}: ${first.msg}`;
    }
    const message = (detail as { message?: unknown } | undefined)?.message;
    if (typeof message === 'string' && message) return message;
  } catch {
    // Not JSON: the status says enough.
  }
  return error.status === 404 ? 'This isn’t there any more.' : error.message;
}
