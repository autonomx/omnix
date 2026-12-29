import { afterEach, describe, expect, it } from 'vitest';
import { cardAgreedTo, forgetRpgTurnOffers, recordRpgTurnOffers, type RpgTurnSuggestion } from './rpgTurnOffers';

const SESSION = 'campaign:yes';

function card(label: string, action: Record<string, unknown>, refused = ''): RpgTurnSuggestion {
  return { label, command: `I ${label}.`, action, refused } as unknown as RpgTurnSuggestion;
}

const make = card('make rations', { family: 'craft', agreed: ['plan:item:ration:1'] });
const look = card('look around', { family: 'look' });

afterEach(() => forgetRpgTurnOffers(SESSION));

describe('a typed yes after the game asked first', () => {
  it.each([
    'Yes', 'yes.', 'Ok, go ahead', 'Go ahead', "I'll do it", 'I\u2019ll do it anyway', 'Yes, I go ahead and make them.', 'Sure',
  ])('goes on with the one card: %s', (line) => {
    recordRpgTurnOffers(SESSION, { choices: [make, look] });
    expect(cardAgreedTo(SESSION, line)).toBe(make);
  });

  it.each(['', '...', 'No', 'Yes, but first I eat', 'I go ahead to the market', 'I make travel rations', 'Yesterday'])(
    'leaves a line that says anything else: %s', (line) => {
      recordRpgTurnOffers(SESSION, { choices: [make] });
      expect(cardAgreedTo(SESSION, line)).toBeUndefined();
    });

  it('does not choose between two ways to go on, and takes no refused one', () => {
    recordRpgTurnOffers(SESSION, { choices: [make, card('leave', { leaving: true })] });
    expect(cardAgreedTo(SESSION, 'Yes')).toBeUndefined();
    recordRpgTurnOffers(SESSION, { choices: [card('make', { agreed: ['x'] }, 'No grain.')] });
    expect(cardAgreedTo(SESSION, 'Yes')).toBeUndefined();
  });

  it('answers nothing when the last turn asked nothing', () => {
    expect(cardAgreedTo(SESSION, 'Yes')).toBeUndefined();
    recordRpgTurnOffers(SESSION, { choices: [look] });
    expect(cardAgreedTo(SESSION, 'Yes')).toBeUndefined();
  });
});
