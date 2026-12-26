import { setRpgMusicOn, useRpgMusicSettings } from './rpgMusicSettings';
import { useRpgMusic } from './useRpgMusic';
import './PlayedMusic.css';

export function PlayedMusic({ campaignId, cues, withSwitch }: { campaignId: string; cues: string[]; withSwitch: boolean }) {
  const { on } = useRpgMusicSettings();
  const hasMusic = useRpgMusic(campaignId, cues);
  if (!withSwitch || !hasMusic) return null;
  return (
    <button className="rpg-music-switch" type="button" aria-pressed={on} onClick={() => setRpgMusicOn(!on)}>
      {on ? 'Music on' : 'Music off'}
    </button>
  );
}
