# The aspiration topic set (npc-lives.md, section 8)

Typed lines to someone who has told the hero they want to learn smithing, read by the turn's own intent call
(`scripts/rpg_owed_intent_gates.py --set aspiration`): asking what they want from life (`aspiration`), urging them on
(`urge_aspiration`), talking them out of it (`dissuade_aspiration`), and talk with them that is none of these.
`{p}`, `{learner}` and `{master}` are filled with the names the scene was given. `topics` must all be in the reading, `not_topics` none. Labels are
Claude's, for the owner's spot check.

The lines tagged `next_step`, 0018 to 0026, came with the hero's two moves for a wish (life-stories-next.md, section 3):
naming somebody who could teach them, and asking that somebody for them. In `tavern_learner` such a person is there, in
`tavern_learner_away` they are not. All nine were right on their first run with prompt 50, and 25 of all 26
([results](../../../../docs/measurements/rpg-aspiration-intent-2026-12-24-prompt50.json)); 0011 is read as persuading,
with the right topic beside it.

Never put a line of this set in the prompt.
