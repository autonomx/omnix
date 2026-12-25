import type { SettingsDocument } from '../../settings';
import type { CampaignChoices } from './campaignChoices';

type Rules = SettingsDocument['rpg'];
type Ruled = 'difficulty' | 'worldActivity' | 'economyPressure' | 'combatLethality';

const RULES: Array<{ key: Ruled; label: string; options: Array<[string, string]> }> = [
  { key: 'worldActivity', label: 'Pace of the world', options: [['quiet', 'Quiet'], ['standard', 'Steady'], ['living_world', 'Busy']] },
  { key: 'difficulty', label: 'Difficulty', options: [['story', 'Easy'], ['normal', 'Normal'], ['harsh', 'Hard']] },
  { key: 'combatLethality', label: 'Danger in fights', options: [['safe', 'Forgiving'], ['normal', 'Normal'], ['deadly', 'Deadly']] },
  { key: 'economyPressure', label: 'Money', options: [['relaxed', 'Easy to come by'], ['normal', 'Normal'], ['strict', 'Tight']] },
];
const PREMISE_MOST = 1000;
/** As many digits as a number keeps exactly in the browser. */
const SEED_DIGITS = 15;

/** Pace, danger, the story's premise and the seed, folded: nobody has to open it (opening-screen.md, 1.4). */
export function MoreChoices({ choices, isOff, onChange }: {
  choices: CampaignChoices; isOff: boolean; onChange: (choices: CampaignChoices) => void;
}) {
  const rule = (change: Partial<Rules>) => onChange({ ...choices, rules: { ...choices.rules, ...change } });
  return (
    <details className="rpg-opening-more-choices">
      <summary>More choices</summary>
      <fieldset disabled={isOff}>
        <legend className="rpg-opening-sr">More choices</legend>
        {RULES.map(({ key, label, options }) => (
          <label key={key}>
            <span>{label}</span>
            <select value={choices.rules[key]} onChange={(event) => rule({ [key]: event.currentTarget.value })}>
              {options.map(([value, words]) => <option key={value} value={value}>{words}</option>)}
            </select>
          </label>
        ))}
        <label className="is-check">
          <input type="checkbox" checked={choices.rules.companions} onChange={(event) => rule({ companions: event.currentTarget.checked })} />
          <span>People may travel with me</span>
        </label>
        <label className="is-check">
          <input type="checkbox" checked={choices.rules.permadeath} onChange={(event) => rule({ permadeath: event.currentTarget.checked })} />
          <span>Death ends the campaign</span>
        </label>
        <label className="is-wide">
          <span>The story you want</span>
          <textarea
            rows={3}
            maxLength={PREMISE_MOST}
            value={choices.premise}
            placeholder="Leave it empty for the world's own story"
            onChange={(event) => onChange({ ...choices, premise: event.currentTarget.value })}
          />
        </label>
        <label>
          <span>Seed</span>
          <input
            inputMode="numeric"
            maxLength={SEED_DIGITS}
            value={choices.seed}
            placeholder="The world's own"
            onChange={(event) => onChange({ ...choices, seed: event.currentTarget.value.replace(/\D/g, '') })}
          />
        </label>
      </fieldset>
    </details>
  );
}
