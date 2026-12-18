import type { Page } from '@playwright/test';
import demo from './rpgDemoCampaign.json' with { type: 'json' };

/**
 * The play screen over a mocked gateway: the demo campaign ("Glimmerdeep Pass", level 14) as the real session routes
 * returned it after two turns with the playthrough suite's scripted model. Everything else the app asks for is
 * empty, except what a spec overrides.
 */
export const SESSION_ID: string = demo.session.session_id;

export interface RpgMockOptions {
  /** The world's look the session read sends (play-screen-look.md, 6.4). */
  table?: { genre: string; art_style: string };
  /** Stored in the browser before the page loads. */
  storage?: Record<string, string>;
  onRequest?: (method: string, path: string) => void;
  /** Answers a turn's request (POST); its first value is the status. */
  turn?: () => { status: number; body: unknown };
}

export async function openRpg(page: Page, options: RpgMockOptions = {}): Promise<void> {
  const session = { ...demo.session, ...(options.table ? { table: options.table } : {}) };
  await page.addInitScript((stored) => {
    for (const [key, value] of Object.entries(stored)) {
      if (window.localStorage.getItem(key) === null) window.localStorage.setItem(key, value);
    }
  }, { 'omnix:rpg:selected-session-id': SESSION_ID, ...options.storage });
  await page.route((url) => url.pathname === '/events' || url.pathname.startsWith('/events/'), (route) => route.abort());
  await page.route((url) => url.pathname.startsWith('/api/'), (route) => {
    const method = route.request().method();
    const path = new URL(route.request().url()).pathname;
    options.onRequest?.(method, path);
    if (method === 'POST' && options.turn && (path === '/api/jobs' || path.endsWith('/turn') || path.endsWith('/turn/stream'))) {
      const { status, body } = options.turn();
      return route.fulfill({ status, json: body });
    }
    if (path === '/api/rpg/sessions') return route.fulfill({ json: demo.sessions });
    if (path === `/api/rpg/sessions/${SESSION_ID}`) return route.fulfill({ json: session });
    if (path === '/api/jobs') return route.fulfill({ json: { jobs: [] } });
    if (path === '/api/assets') return route.fulfill({ json: { assets: [] } });
    if (path === '/api/reports') return route.fulfill({ json: { reports: [] } });
    return route.fulfill({ status: 404, json: { detail: 'not mocked' } });
  });
  await page.goto('/rpg');
  await page.getByRole('log', { name: 'Conversation' }).waitFor({ timeout: 30_000 });
}
