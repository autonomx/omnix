import { useCallback, useRef, useState } from 'react';
import { ApiError } from '../../../api/errors';
import { loadSettingsProfile, rpgCampaignDefaults } from '../../settings';
import { rpgTitleClient, type RpgQuickStartRequest, type RpgTitleCard } from '../api/rpgTitleClient';
import { rpgPlayerMessage } from '../rpgPlayerMessage';

/** The refusals after which the same request would only be refused again. */
const SETTLED = new Set(['quick_start_failed', 'quick_start_deleted', 'quick_start_unknown_hero']);

/** `randomUUID` isn't there on a plain-HTTP address in the house; `getRandomValues` is. */
function newRequestId(): string {
  return Array.from(crypto.getRandomValues(new Uint8Array(16)), (byte) => byte.toString(16).padStart(2, '0')).join('');
}

function refusalCode(error: unknown): string {
  if (!(error instanceof ApiError)) return '';
  try {
    const { detail } = JSON.parse(error.body) as { detail?: { code?: unknown } };
    return typeof detail?.code === 'string' ? detail.code : '';
  } catch {
    return '';
  }
}

/** The player's saved defaults for a new campaign; the game's own where they can't be read. */
async function savedDefaults(): Promise<Pick<RpgQuickStartRequest, 'gameplay' | 'features'>> {
  const profile = await loadSettingsProfile().then((answer) => answer.profile, () => null);
  if (!profile) return {};
  const saved = rpgCampaignDefaults(profile);
  return {
    gameplay: {
      difficulty: saved.difficulty,
      world_activity: saved.worldActivity,
      economy_pressure: saved.economyPressure,
      combat_lethality: saved.combatLethality,
      companions_enabled: saved.companions,
      permadeath: saved.permadeath,
    },
    features: {
      autosave: saved.autosave,
      validator: saved.validator,
      background_soft_audit: saved.backgroundSoftAudit,
      llm_narration: saved.llmNarration,
      image_generation: saved.imageGeneration,
      tts: saved.tts,
      stt: saved.stt,
    },
  };
}

export interface QuickStart {
  isRunning: boolean;
  /** Why the last try gave no campaign, or "". */
  problem: string;
  begin: (heroId: string) => void;
  forget: () => void;
}

/**
 * One wish, one campaign (opening-screen.md, 2.3): while no answer has come, another try sends the same request, and
 * the server answers with the campaign it has already made. The server's own "no", or another hero, begins a new one.
 */
export function useQuickStart(onStarted: (card: RpgTitleCard) => void): QuickStart {
  const [isRunning, setIsRunning] = useState(false);
  const [problem, setProblem] = useState('');
  const request = useRef<RpgQuickStartRequest | null>(null);
  const isSending = useRef(false);

  const begin = useCallback(async (heroId: string) => {
    if (isSending.current) return;
    isSending.current = true;
    setIsRunning(true);
    setProblem('');
    try {
      if (request.current?.hero_id !== heroId) {
        request.current = { hero_id: heroId, request_id: newRequestId(), ...await savedDefaults() };
      }
      const card = await rpgTitleClient.quickStart(request.current);
      request.current = null;
      onStarted(card);
    } catch (error) {
      if (SETTLED.has(refusalCode(error))) request.current = null;
      setProblem(rpgPlayerMessage(error, 'The game did not answer.'));
    } finally {
      isSending.current = false;
      setIsRunning(false);
    }
  }, [onStarted]);

  const forget = useCallback(() => setProblem(''), []);
  return { isRunning, problem, begin: (heroId) => void begin(heroId), forget };
}
