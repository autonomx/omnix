/**
 * The World Forge's choice of pictures and its "Met in your campaigns" (docs/rpg/design/looks.md, "Painted mode";
 * Q-284, Q-287 to Q-291). A world is drawn (the default) or painted. In a painted world, what its campaigns' heroes
 * have met (people, creatures, item kinds) waits here to be painted; painting runs only when the owner presses the
 * button, never during play. Until a picture is ready, play shows the drawing.
 */

import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { unwrap } from '../../api/http';
import { api } from './api/gateway';
import type { components } from './api/generated';
import { pictureUrl } from './figures/pictures';
import './RpgWorldCampaignPictures.css';

type CampaignImages = components['schemas']['RpgCampaignImagesResponse'];
type PictureMode = CampaignImages['mode'];

const THING_WORDS: Record<string, string> = { creature: 'Creature', person: 'Person', item: 'Item' };
const STATUS_WORDS: Record<string, string> = {
  missing: 'Not painted', stale: 'Out of date', failed: 'Failed', queued: 'Queued', generating: 'Painting', ready: 'Painted',
  rejected: 'Rejected',
};

/** While a picture is painted, the section asks again this often. */
const PAINTING_REFETCH_MS = 10_000;

export function RpgWorldCampaignPictures({ worldId }: { worldId: string }) {
  const queryClient = useQueryClient();
  const [feedback, setFeedback] = useState('');
  const key = ['feature', 'rpg', 'world-campaign-images', worldId];
  const query = useQuery({
    queryKey: key,
    queryFn: async (): Promise<CampaignImages> => unwrap(api.GET('/api/rpg/worlds/{world_id}/campaign-images', {
      params: { path: { world_id: worldId } },
    })),
    refetchInterval: (state) => ((state.state.data as CampaignImages | undefined)?.targets
      .some((row) => row.status === 'queued' || row.status === 'generating') ? PAINTING_REFETCH_MS : false),
  });
  const mode = useMutation({
    mutationFn: (next: PictureMode) => unwrap(api.PUT('/api/rpg/worlds/{world_id}/pictures', {
      params: { path: { world_id: worldId } }, body: { mode: next },
    })),
    onSuccess: async (result) => {
      setFeedback(result.mode === 'painted' ? 'Campaigns show painted pictures where they are ready.' : 'Campaigns show drawn pictures.');
      await queryClient.invalidateQueries({ queryKey: key });
    },
    onError: (cause) => setFeedback(cause instanceof Error ? cause.message : 'The choice could not be saved.'),
  });
  const paint = useMutation({
    mutationFn: () => unwrap(api.POST('/api/rpg/worlds/{world_id}/campaign-images/generate', {
      params: { path: { world_id: worldId } }, body: { target_ids: [] },
    })),
    onSuccess: async (result) => {
      setFeedback(`Painting ${result.jobs.length} picture${result.jobs.length === 1 ? '' : 's'}.`);
      await queryClient.invalidateQueries({ queryKey: key });
    },
    onError: (cause) => setFeedback(cause instanceof Error ? cause.message : 'Painting could not start.'),
  });

  const data = query.data;
  const current: PictureMode = data?.mode ?? 'drawn';
  const targets = data?.targets ?? [];
  const waiting = data?.waiting ?? 0;
  return (
    <section aria-label="Pictures in play" className="rpg-world-campaign-pictures">
      <div className="rpg-world-campaign-pictures-heading">
        <h3>Pictures in play</h3>
        <div aria-label="Pictures" className="rpg-world-campaign-pictures-mode" role="radiogroup">
          {(['drawn', 'painted'] as const).map((choice) => (
            <label key={choice}>
              <input checked={current === choice} disabled={!data || mode.isPending} name={`pictures-${worldId}`}
                onChange={() => mode.mutate(choice)} type="radio" value={choice} />
              {choice === 'drawn' ? 'Drawn' : 'Painted'}
            </label>
          ))}
        </div>
      </div>
      <p>
        {current === 'painted'
          ? 'Campaigns show the painted picture of each person, creature and item kind once it is ready, and its drawing until then.'
          : 'Campaigns draw every person, creature and item in the world’s style. Choose Painted to show painted pictures instead.'}
      </p>
      <div className="rpg-world-campaign-pictures-met">
        <h4>Met in your campaigns</h4>
        <span>{targets.length} met · {waiting} waiting to be painted</span>
        <button disabled={!waiting || paint.isPending} onClick={() => paint.mutate()} type="button">
          {paint.isPending ? 'Starting…' : `Paint ${waiting} waiting`}
        </button>
      </div>
      {query.isError ? <p className="rpg-world-catalog-error">Unable to read what your campaigns have met.</p> : null}
      {feedback ? <p aria-live="polite" className="rpg-authoring-feedback">{feedback}</p> : null}
      {targets.length ? (
        <ul aria-label="Met in your campaigns" className="rpg-world-campaign-pictures-list">
          {targets.map((row) => {
            const name = typeof row.metadata.entity_name === 'string' ? row.metadata.entity_name : row.entity_id;
            const campaign = typeof row.metadata.campaign_title === 'string' ? row.metadata.campaign_title : '';
            return (
              <li key={row.target_id}>
                {row.active_asset_id ? <img alt="" loading="lazy" src={pictureUrl(row.active_asset_id)} /> : <span aria-hidden="true" className="rpg-world-campaign-pictures-blank" />}
                <div>
                  <strong>{name}</strong>
                  <small>{THING_WORDS[row.target_type] ?? row.target_type}{campaign ? ` · ${campaign}` : ''}</small>
                </div>
                <span className="rpg-world-campaign-pictures-status">{STATUS_WORDS[row.status] ?? row.status}</span>
              </li>
            );
          })}
        </ul>
      ) : data ? <p className="rpg-world-campaign-pictures-empty">Nothing met yet: what heroes meet in this world’s campaigns gathers here.</p> : null}
    </section>
  );
}
