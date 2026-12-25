import { useQuery } from '@tanstack/react-query';
import { rpgTitleClient } from '../api/rpgTitleClient';
import { DrawnScene } from './DrawnScene';
import { pictureKeyOf, type SceneView } from './sceneView';

/** The place behind the story: its painting where the title screen had one made (Q-1097). Play only shows it. */
export function PlayedScene({ campaignId, view }: { campaignId: string; view: SceneView }) {
  const key = pictureKeyOf(view);
  const picture = useQuery({
    queryKey: ['feature', 'rpg', 'played-scene-picture', campaignId, key],
    queryFn: () => rpgTitleClient.picture(campaignId, key),
    retry: false,
  });
  return <DrawnScene view={view} picture={picture.data?.picture} />;
}
