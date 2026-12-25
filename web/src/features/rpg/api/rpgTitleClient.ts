import { unwrap } from '../../../api/http';
import { api } from './gateway';
import type { components } from './generated';

export type RpgTitleCard = components['schemas']['RpgTitleCard'];
export type RpgTitleFigure = components['schemas']['RpgTitleFigure'];
export type RpgTitleResponse = components['schemas']['RpgTitleResponse'];
export type RpgReadyHero = components['schemas']['RpgReadyHero'];
export type RpgQuickStartPage = components['schemas']['RpgQuickStartPage'];
export type RpgQuickStartRequest = components['schemas']['RpgQuickStartRequest'];
export type RpgScene = components['schemas']['RpgScene'];

/** The title screen's calls (opening-screen.md, 2.2 and 2.3). None of them plays a turn; only the quick start makes a
 *  campaign, one for each `request_id` however often it is sent. */
export const rpgTitleClient = {
  title: async (campaignId = ''): Promise<RpgTitleResponse> =>
    await unwrap(api.GET('/api/rpg/title', { params: { query: campaignId ? { campaign_id: campaignId } : {} } })),
  recap: async (campaignId: string): Promise<string> =>
    (await unwrap(api.GET('/api/rpg/title/{campaign_id}/recap', { params: { path: { campaign_id: campaignId } } }))).recap,
  quickStart: async (body: RpgQuickStartRequest): Promise<RpgTitleCard> =>
    (await unwrap(api.POST('/api/rpg/quick-start', { body }))).card,
};
