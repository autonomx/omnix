import { unwrap } from '../../../api/http';
import { api } from './gateway';
import type { components } from './generated';

export type RpgTitleCard = components['schemas']['RpgTitleCard'];
export type RpgTitleFigure = components['schemas']['RpgTitleFigure'];
export type RpgTitleResponse = components['schemas']['RpgTitleResponse'];
export type RpgScene = components['schemas']['RpgScene'];

/** The title screen's reads (opening-screen.md, 2.2). None of them plays a turn or changes a campaign. */
export const rpgTitleClient = {
  title: async (campaignId = ''): Promise<RpgTitleResponse> =>
    await unwrap(api.GET('/api/rpg/title', { params: { query: campaignId ? { campaign_id: campaignId } : {} } })),
  recap: async (campaignId: string): Promise<string> =>
    (await unwrap(api.GET('/api/rpg/title/{campaign_id}/recap', { params: { path: { campaign_id: campaignId } } }))).recap,
};
