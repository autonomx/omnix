import {
  HERO_FAMILY_MOST,
  HERO_KIN_NAME_MAX_CHARS,
  HERO_KIN_WHO,
  PARENTS_STATES,
  heroFamilyProblem,
  type HeroBand,
  type HeroFamily,
  type HeroKinWho,
  type PartnerState,
} from './rpgHeroFamily';

/** The wizard's family step (family.md, section 9): the hero's age and up to three relatives, all optional. */
export function RpgHeroFamilyField({ className, value, onChange }: {
  className: string;
  value: HeroFamily;
  onChange: (value: HeroFamily) => void;
}) {
  const problem = heroFamilyProblem(value);
  const parents = value.relatives.filter((row) => row.who === 'parent').length;
  const set = (index: number, patch: Partial<HeroFamily['relatives'][number]>) =>
    onChange({ ...value, relatives: value.relatives.map((row, at) => (at === index ? { ...row, ...patch } : row)) });
  return (
    <fieldset className={className}>
      <legend>Family (optional)</legend>
      <label>
        <span>Your hero is</span>
        <select value={value.band} onChange={(event) => onChange({ ...value, band: event.target.value as HeroBand })}>
          <option value="adult">an adult</option>
          <option value="elder">an elder</option>
        </select>
      </label>
      {value.relatives.map((row, index) => (
        <div className="rpg-create-kin-row" key={index}>
          <select aria-label={`Relative ${index + 1}`} value={row.who}
            onChange={(event) => set(index, { who: event.target.value as HeroKinWho })}>
            {HERO_KIN_WHO.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}
          </select>
          <input aria-label={`Relative ${index + 1} name`} value={row.name} maxLength={HERO_KIN_NAME_MAX_CHARS}
            placeholder="Their name" onChange={(event) => set(index, { name: event.target.value })} />
          {row.who === 'step_parent' ? (
            <>
              <select aria-label={`Relative ${index + 1} bond`} value={row.state ?? 'wed'}
                onChange={(event) => set(index, { state: event.target.value as 'wed' | 'couple' | 'separated' })}>
                <option value="wed">married to your parent</option>
                <option value="couple">your parent's partner</option>
                <option value="separated">separated from your parent</option>
              </select>
              <label><input type="checkbox" checked={row.raised === true}
                onChange={(event) => set(index, { raised: event.target.checked })} /> raised you</label>
            </>
          ) : null}
          {row.who === 'child' && value.band === 'elder' ? (
            <label><input type="checkbox" checked={row.grown === true}
              onChange={(event) => set(index, { grown: event.target.checked })} /> grown</label>
          ) : null}
          <button type="button" onClick={() => onChange({ ...value, relatives: value.relatives.filter((_, at) => at !== index) })}>
            Remove
          </button>
        </div>
      ))}
      {parents === 2 ? (
        <label>
          <span>Your parents were</span>
          <select value={value.parents ?? 'wed'} onChange={(event) => onChange({ ...value, parents: event.target.value as PartnerState })}>
            {PARENTS_STATES.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}
          </select>
        </label>
      ) : null}
      {value.relatives.length < HERO_FAMILY_MOST ? (
        <button type="button" onClick={() => onChange({ ...value, relatives: [...value.relatives, { who: 'parent', name: '' }] })}>
          Add a relative
        </button>
      ) : null}
      <small>{problem || 'People of the world, who live and remember like anyone. A young child lives with your spouse or another relative chosen here.'}</small>
    </fieldset>
  );
}
