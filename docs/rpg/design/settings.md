# Settings: the player tunes how their campaign plays (built 2026-12-07, uncommitted)

Owner decisions: roadmap §7 Q-46 (which settings), Q-47 (changed at any time, as a turn; a hardcore campaign's only
get harder), Q-48 (the New Game wizard's difficulty, economy, combat lethality and world activity become presets).
The rule for adding one, the presets and the words: Q-564 to Q-568 (takes-inspector-pacing-settings.md, section 4).
Rules in `rules/settings.py`; the panel is `web/src/features/rpg/RpgSettingsPanel.tsx`.

## The rule for adding a setting (Q-564)

Asked of every plan's Settings section, and of every review:

1. **A complete, sensible default for new games.** If one choice serves most players, the feature needs no setting.
   Off as a new game's default is right only when not using the system is itself a reasonable preference, never to
   hide a system that is not finished. An upgraded campaign keeping a new system off is a separate matter: it
   protects a game already under way.
2. **Out of the New Game wizard** unless it must be decided before the first turn and has no safe default.
3. **One control per idea.** A preset beats several rows; **Custom** opens the preset's rows.
4. **Shown only where it can matter**: a setting that counts only beside another names it (`Setting.while_on`), and the
   panel hides it while that one is Off (Family pace beside Family).
5. **Justified before built.** The plan's Settings section says what goes wrong without the control, why a default or
   an existing control cannot cover it, and who will use it. A section that cannot say all three adds no setting.
6. **Words a player understands**, one vocabulary for one kind of scale, a description on every row, and the panel's
   accessibility as now (radio groups, labels, keyboard). The words: intensity is Off, Gentle, Normal, Harsh;
   activity Quiet, Normal, Busy; turbulence Calm, Normal, Turbulent; strictness Relaxed, Normal, Strict; a rate Slow,
   Normal, Fast; a frequency Off, Fewer, Normal, More. A label is free to change; a stored value never is.

## What the player experiences

**More → Settings** opens a panel beside the story. Each setting is a row of choices, grouped: survival needs, time,
on the road, danger, economy & growth, the world, the party. The player picks what they want and presses **Apply**: the story shows "Settings
changed: Thirst Off, Time pace Fast.", no game time passes, and the change holds from the next turn. **Undo** takes
it back like any turn. In a hardcore campaign the easier choices are greyed out: its settings only get harder.

**The panel (2026-12-19).** Each group folds, and its heading says what it is set to ("All default", "Prices: High"), so
all of them fit the docked column at once; the first starts open, and the browser keeps which are. A row's words stand
over its choices, and beside them only in a wide panel (the panel's own width decides, not the window's). A row that is
not at its default says so ("Default: Normal"), and one changed here says what it was ("Was Normal"). The bar with the
changes, Discard and Apply shows once something is changed, and stays in view while the panel scrolls.

**What this browser keeps.** The music and the first-time tips (**Tips**, and **Show tips again**) stand under the
campaign's settings but are not part of it: they change at once, send no turn and hold for every campaign played in
this browser (after-hollowmere-plan.md, section 9).

A new campaign starts from the wizard's choices: Story difficulty means slow needs, fewer road encounters and easy
checks; Harsh the opposite; a relaxed economy low prices, a strict one high; safe or deadly combat gentle or deadly
blows; a quiet or living world a quiet or busy one. Before settings these choices were saved and read by no rule.

**Presets.** A group may hold presets, one choice over several of its settings (`PRESETS`). **Needs** covers hunger,
thirst, fatigue, going without and the days without food and water (Off, Gentle, Normal, Harsh); **Danger on the
way** hostile encounters, camp encounters and others' fights; **Meetings on the way** travellers, situations and the
game master's specials (both Off, Fewer, Normal, More). A preset is shown by name when every one of its settings holds
its value, and as **Custom** otherwise; choosing Custom opens the settings themselves. A preset is a view: choosing
one changes the settings that differ in one turn, refused whole or made whole, so a hardcore campaign is never left
half on one, and the panel greys out a preset the rule would refuse and says why. A Story game shows Needs Gentle and
Danger on the way Fewer; a Harsh game Needs Harsh and Danger on the way More. A tuning setting with no preset waits
under its group's **Advanced** (how much each person remembers of you).

## Rules (deterministic; seeded rolls named by purpose)

| Setting | Choices (Normal first unless named) | What it scales | Where |
|---------|------------------------------------|----------------|-------|
| Hunger, Thirst, Fatigue | Off 0%, Slow 50%, **Normal 100%**, Fast 150% | each need's rise per turn (+1, +2, +1 on a standard turn) | `world_tick._needs` |
| Eat and drink by yourself (`auto_meals`) | **On**, Off | who is fed unasked: On, the hero in a town too, before 45; Off, the hero on the road only, companions from the pack. Shown while hunger or thirst is on | `rules/meals/feed.py`, `settings.eats_unasked` |
| Buy food and drink by yourself (`auto_buy_meals`) | **On**, Off | whether a town's meal is bought unasked, with coin that isn't owed within the week. Shown, and read, only while the one above is on | `rules/meals/counter.py`, `settings.may_buy_meals` |
| Time pace | Slow 50%, **Normal**, Fast 200% | an ordinary action's minutes: look, wait a while, talk, trade, a check, a search, an ability or free action, each road | `run._paced`, `travel._leg` |
| Hostile encounters (`road_encounters`) | Off, Fewer 50%, **Normal**, More 150% | the chance a dangerous region's creature bars the way (severity above the floor), and a hostile band's (Q-89); planned (enemies.md): also champions (Off: none), while rooms, masters and the hunt are not rolled and stay | `pressures.road_encounter`, `wayside.due` |
| Others' fights | Off, Fewer, **Normal**, More | the chance of coming on others fighting in the wild (encounters.md) | `wayside.due` |
| Damage taken | Gentle 75%, **Normal**, Deadly 125% | each blow that lands on the hero or a companion (at least 1) | `fight._strike` |
| Prices | Low 85%, **Normal**, High 125% | every offer's price, before scarcity, trust and haggling; no reason is told | `trade.price_of` |
| Experience | Slow 50%, **Normal**, Fast 150%, Very fast 200% | every award (quests, fights, discoveries, checks) | `progression.gain` |
| Check difficulty | Easy −2, **Normal**, Hard +2 | every try's difficulty; experience and practice are paid by the try's own difficulty | `checks.check` |
| World activity | Quiet, **Normal** (`standard`), Busy | the game master's events a day (1, 3, 5) and the world's pressures (50%, 100%, 150% of the hours the clock crosses, at most 12) | `direction.allows`, `world_tick` |
| Travellers, Situations, Game master specials | Off, Fewer, **Normal**, More | the chance of each kind of wayside encounter (encounters.md, Q-89); not a difficulty: a hardcore campaign may change them either way | `wayside.due` |
| How much each person remembers of you (`memory_per_person`, Advanced) | 10, 20, **50**, 100, 200 | how many memories of the hero each person keeps (Q-68); lowering it drops nothing until that person next gains one (Q-73); not a difficulty, so a hardcore campaign may change it either way | `people_memory` (memory.md) |

- **A fraction is a seeded chance.** A percentage of a small figure (half of +1 hunger) rises by the whole part and
  by one more on a seeded roll the size of the rest (`settings.scaled`, `setting.<key>|<turn key>`), so a slow need
  rises on about every other turn, the same turns in a replay. Damage, prices, experience and minutes round.
- **A time the action names is not paced.** Sleeping until morning, waiting until evening or for three hours, a lost
  fight's hours and time away keep their length; `Resolution.paced` marks the ordinary ones. Travel paces its own
  roads, so its line names the paced minutes ("the way takes 280 minutes").
- **A change is a turn** (`settings` mechanic, owner `rules/settings.py:change`): the settings named, refused when
  one is not the game's, when nothing differs, or, in a hardcore campaign, when any of them is easier (a larger
  need, damage, price, check or encounter figure is harder; less experience is harder; time pace and world activity
  are neither). Like a wish noted for the game master, it counts no turn of the hero's and takes no time; the game's
  own line, no model call.
- **Defaults are the game as it played.** A setting a campaign does not keep reads as its default; at Normal every
  rule computes exactly what it did before (the published-world golden moved only its document hashes).

## State it changes (StateChange types)

`SettingsChanged` (`settings`: each named setting's new value; the others stand), written to
`simulation_state.campaign_rules.settings`, which the meta section owns beside `hardcore` and `story_quests`. New
campaigns keep every setting from the wizard's choices. Document version 21 (`campaign_state._to_v21_settings`)
gives an older campaign the settings its kept wizard choices name (`state.mechanics.setup_effects`), the defaults
when it kept none.

## What the narrator is told

Nothing: a settings turn is the game's own line. The rules' outcomes it scales (a need's level, a price, a blow) are
told as they always were.

## Scenarios

`src/tests/unit/rpg/test_settings.py` (each setting at its rule, the change and its refusals, the upgrade, the
panel's view, presets and their refusals, the words) and `src/tests/rpg/playthrough/test_settings.py` (the wizard's Story preset, a change as a turn that
takes no time, thirst Off and time Fast followed by a look, Undo, hardcore refused easier and allowed harder, a preset chosen and undone).

## Out of scope

- **How many people a town has** (raised 2026-12-07): Q-26 makes it the world's setting, read when a town is first
  peopled and shared by every campaign of the world. A per-campaign count would reopen Q-26; it is a new question.
- The balance simulation's bands are measured at Normal only.
- The game master is not told the settings; world activity bounds its events, it does not steer them.
