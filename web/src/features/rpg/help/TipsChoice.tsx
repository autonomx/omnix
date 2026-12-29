import { ChoiceRow } from '../RpgSettingsRow';
import { setTips, useTipsMemory } from './tips';

const CHOICES = [{ value: 'off', label: 'Off' }, { value: 'on', label: 'On' }];

/** The tips' switch and the way to see them all again: kept in this browser, for every campaign. */
export function TipsChoice() {
  const memory = useTipsMemory();
  return (
    <div className="rpg-tips-choice">
      <ChoiceRow choices={CHOICES} id="rpg-tips" label="Tips" pending={false} value={memory.on ? 'on' : 'off'}
        description="A short tip above the box when something happens for the first time. Kept on this device, for every campaign."
        onChoose={(value) => setTips(value === 'on')} />
      {memory.on && memory.seen.length ? (
        <button className="rpg-secondary-button" onClick={() => setTips(true)} type="button">Show tips again</button>
      ) : null}
    </div>
  );
}
