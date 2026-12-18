import { describe, expect, it } from 'vitest';
import { creedChoicesFor } from './RpgStartingChoices';

const revisions = [{
  revision: 2,
  creeds: [
    { id: 'ash', name: 'the Ashen Oath', description: '', held_at: ['loc:cinderhold'] },
    { id: 'glass', name: 'the Choir of the Glass', description: '', held_at: ['loc:valecourt', 'loc:grove'] },
  ],
}];

describe('creedChoicesFor', () => {
  it('offers only the creeds held where the opening starts, as the launch accepts them', () => {
    expect(creedChoicesFor(revisions, 2, 'loc:grove').map((creed) => creed.id)).toEqual(['glass']);
    expect(creedChoicesFor(revisions, 2, 'loc:nowhere')).toEqual([]);
  });

  it('offers every creed of the revision when the start is unknown, and none for another revision', () => {
    expect(creedChoicesFor(revisions, 2).map((creed) => creed.id)).toEqual(['ash', 'glass']);
    expect(creedChoicesFor(revisions, 3, 'loc:grove')).toEqual([]);
  });
});
