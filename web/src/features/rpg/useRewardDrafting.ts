import { useState } from 'react';
import { useMutation } from '@tanstack/react-query';
import { rpgWorldPlaySectionsClient, type RpgPlaySectionsDraft, type RpgRewardsProposal } from './api/rpgWorldPlaySectionsClient';
import { QUESTS, type NameOf } from './rpgPlaySectionFields';
import { withRewards } from './rpgRewardFields';

/** World Forge's reading of what a world's quests give, one quest at a time, each shown as it comes. What came before
 * a failure stays for the author to read. */
export function useRewardDrafting(worldId: string, name: NameOf, said: (message: string) => void, fail: (error: unknown) => void) {
  const [proposals, setProposals] = useState<RpgRewardsProposal[]>([]);
  const asked = useMutation<void, Error, string[]>({
    mutationFn: async (questIds) => {
      for (const [index, questId] of questIds.entries()) {
        said(`World Forge is reading what ${name(questId)} promises (${index + 1} of ${questIds.length})…`);
        const answer = await rpgWorldPlaySectionsClient.draftRewards(worldId, questId);
        setProposals((current) => [...current.filter((row) => row.quest_id !== questId), answer]);
      }
    },
    onSuccess: () => said('World Forge said what the rewards are. Read them below, and keep what is right.'),
    onError: fail,
  });
  return {
    proposals,
    pending: asked.isPending,
    ask: asked.mutate,
    drop: (gone: RpgRewardsProposal[]) => setProposals((current) => current.filter((row) => !gone.includes(row))),
    clear: () => setProposals([]),
    into: (draft: RpgPlaySectionsDraft, kept: RpgRewardsProposal[]) => kept.reduce(
      (next, row) => (row.proposal ? withRewards(next, row.proposal, () => QUESTS.blank([])) : next), draft),
  };
}
