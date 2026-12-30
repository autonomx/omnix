"""The RPG system map's ``client`` nodes: the play screen and World Forge in the web app (rpg_system_map_data.py)."""
from __future__ import annotations

from rpg_system_map_paths import W
from system_map_data import node

WEB_NODES = [
    node("web_play", "Play screen", "client",
         "/rpg workspace: the scene text, the composer, story cards and replies, the player rail (sheet, party, quests, "
         "loadout), the outcome card, dice, the combat surface, settings and save points. Lazy-loaded by module.ts; "
         "backend modules rpg and hermes. Presentation only: every state change is a POST that becomes a turn. The root "
         "is the motion scope and holds four named areas (hero, story, panel, rail), docked or sheet by its own "
         "measured width; a table theme (themes/, followed from the world's genre, chosen in the browser) dresses it.",
         [W], key_files=[W + "module.ts", W + "RpgWorkspace.tsx", W + "RpgActionComposer.tsx", W + "RpgSceneText.tsx",
                         W + "RpgStoryCards.tsx", W + "RpgPlayerRail.tsx", W + "RpgMemberGear.tsx", W + "RpgPersonTabs.tsx", W + "RpgPeopleFold.tsx", W + "RpgCombatSurface.tsx", W + "RpgDice.tsx",
                         W + "useRpgAddressee.ts", W + "RpgPlayPanels.tsx", W + "useRpgLayout.ts",
                         W + "rpgTableThemes.ts"],
         invariants=["Browser state is presentation only; the campaign document is the server's.",
                     "No global stylesheet holds an .rpg- rule; a theme file holds tokens only "
                     "(scripts/check_play_screen_look.py).",
                     "The guise, hearing and captives cards (RpgIntrigueCards.tsx) show what the server's public view "
                     "says and no more: never who was taken in or who knows."],
         tests=[W + "RpgWorkspace.test.tsx", W + "rpgTableThemes.test.ts", "web/tests/e2e/rpg-play-screen.spec.ts",
                "web/tests/e2e/rpg-table-themes.spec.ts"],
         docs=["docs/rpg/design/play-screen-look.md"]),
    node("web_opening", "Title screen", "client",
         "What /rpg opens with (opening/RpgOpening): the campaign in front, its recap, the other campaigns' cards, "
         "New campaign and Worlds; for a new player, and behind Quick start, \"Who are you?\" with three ready-made "
         "heroes (RpgFirstVisit), whose request keeps its id until the server has answered; All campaigns "
         "(RpgAllCampaigns): search, rename, save to a file, import, delete with Undo, Recently deleted. It mounts the play screen when the player enters, keeps its scene in front until the "
         "campaign is loaded, and remembers for ten minutes, per tab, that the player was in play. sceneArt/ draws the "
         "scene behind it as SVG layers from a card's closed words (ground, light, sky, season, art style).",
         [W + "opening/", W + "sceneArt/", W + "api/rpgTitleClient.ts", W + "rpgStyles.ts"],
         key_files=[W + "opening/RpgOpening.tsx", W + "opening/RpgTitlePage.tsx", W + "opening/openingMemory.ts",
                    W + "opening/RpgAllCampaigns.tsx",
                    W + "sceneArt/drawScene.ts", W + "sceneArt/sceneView.ts"],
         invariants=["No turn is sent, and no campaign's play screen is mounted, before the player enters.",
                     "A drawing is standalone SVG markup made by code; a model never draws it (Q-285).",
                     "The remembered front card belongs to the title screen alone; play panels take the entered "
                     "campaign's id."],
         tests=[W + "opening/RpgOpening.test.tsx", W + "opening/openingMemory.test.ts",
                W + "opening/RpgAllCampaigns.test.tsx", W + "sceneArt/sceneArt.test.ts",
                "web/tests/e2e/rpg-opening.spec.ts"],
         docs=["docs/rpg/design/opening-screen.md"]),
    node("web_help", "Tips and the guide", "client",
         "First-time help (after-hollowmere-plan.md, 9). At most eight tips from a fixed list, one a turn, on a card "
         "above the box: help/useRpgTips finds the moments in what the turn told, help/tips keeps the order, what waits "
         "and what was seen in this browser, for every campaign. The title screen turns them on for somebody without a "
         "campaign. How to play (title screen, header) opens help/player-guide.md, the one source of the guide.",
         [W + "help/"],
         key_files=[W + "help/tips.ts", W + "help/useRpgTips.ts", W + "help/RpgTipCard.tsx",
                    W + "help/RpgGuideDialog.tsx", W + "help/player-guide.md"],
         invariants=["A tip sends no turn, calls no model and leaves nothing in the campaign.",
                     "Never two tips in one turn, and none while the storyteller tells or the dice roll."],
         tests=[W + "help/tips.test.ts", W + "help/RpgTipCard.test.tsx", W + "help/RpgGuideDialog.test.tsx"],
         docs=["docs/rpg/design/after-hollowmere-plan.md"]),
    node("web_turn", "Turn store & stream", "client",
         "rpgTurnUiStore installs a fetch interceptor for turn POSTs and follows each submission on its SSE stream "
         "(accepted, committed, outcome, narration.delta/final, error), polling the turn draft when EventSource is "
         "missing. useRpgResumeAfterAway sends the time away as a world_tick turn. useRpgTakes asks for another take of "
         "the latest turn, follows the take's own stream and settles which telling the turn shows (RpgTakes).",
         [W + "rpgTurn*", W + "useRpgResumeAfterAway.ts", W + "rpgPlayerMessage.ts", W + "RpgTakes*", W + "useRpgTakes.ts",
          W + "api/rpgTakesClient.ts"],
         key_files=[W + "rpgTurnUiStore.ts", W + "rpgTurnEntries.ts", W + "rpgTurnOffers.ts"],
         tests=[W + "rpgTurnUiStore.test.ts", W + "RpgTakes.test.tsx"],
         docs=["docs/rpg/design/turn-stream.md", "docs/rpg/design/takes-inspector-pacing-settings.md"]),
    node("web_maps", "Maps & tactical grid", "client",
         "The map dialog: world, region, town, interior and site levels drawn in SVG from the server's drawn maps "
         "(mapArt/), painted surfaces under them, people and creature figures, the tactical grid in a fight. Browsing "
         "known places is a read; travel and grid moves are turns.",
         [W + "RpgMap*", W + "rpgMap*", W + "RpgTacticalGrid*", W + "rpgTacticalGrid*", W + "mapArt/", W + "figures/",
          W + "RpgGridMinimap.tsx", W + "RpgGridBoard.tsx", W + "rpgLocalMap.ts", W + "RpgInteriorRedesign*"],
         key_files=[W + "RpgMapDialog.tsx", W + "RpgMapSurface.tsx", W + "RpgTacticalGrid.tsx", W + "mapArt/MapArtLayer.tsx"],
         docs=["docs/rpg/design/maps.md"]),
    node("web_forge", "World Forge & library", "client",
         "Worlds & Campaigns library, World Forge authoring (topics, dossiers, generation runs and review, maps, "
         "pictures, population, play sections, main story, growth tree), bundle transfer, community worlds and the "
         "player's own hero.",
         [W + "RpgWorld*", W + "rpgWorld*", W + "RpgCreateCampaignWizard.css", W + "publishedOpening*", W + "rpgCreateCampaignState*",
          W + "rpgWizardDefaults*", W + "RpgCampaignCharacter*", W + "useRpgHeroForm.ts", W + "useRpgCampaignCreation.ts",
          W + "RpgCommunityWorlds*", W + "RpgSharedWorldAdoptDialog.tsx",
          W + "rpgSharedWorld.ts", W + "RpgStarterBubblePromotionPanel*", W + "RpgAddWorldEntity*", W + "RpgEntityPlayFields*",
          W + "RpgPlaySectionForm.tsx", W + "rpgPlaySectionFields.ts"],
         key_files=[W + "RpgWorldAuthoringWorkspace.tsx", W + "RpgWorldGenerationPanel.tsx", W + "RpgCampaignCharacterStep.tsx",
                    W + "RpgWorldCampaignSetup.tsx"],
         docs=["docs/rpg/world-author-guide.md", "docs/rpg/design/world-forge-campaigns.md"]),
    node("web_voices", "Voices", "client",
         "Speaks the narration and people's lines: asks for the turn's speech plan, then one speech-audio request per "
         "sentence; the voices panel picks or designs a speaker's voice.",
         [W + "rpgVoices*", W + "RpgVoices*", W + "RpgVoiceDesigns*", W + "RpgSpeakButton*"],
         key_files=[W + "rpgVoices.ts"], tests=[W + "rpgVoices.test.ts"], docs=["docs/rpg/design/designed-voices.md"]),
    node("web_chatter", "Around you & chatter", "client",
         "Who talks near the hero. Talk that matters is read with the turn; chatter has a clock of its own here "
         "(rpgChatterPlayer.ts), which waits while the player has something else to attend to, asks for one conversation "
         "and shows it a line at a time, asking before each whether it still stands.",
         [W + "RpgAroundYou*", W + "RpgTalkFaces.tsx", W + "rpgTalkRead.ts", W + "RpgChatter*", W + "rpgChatter*",
          W + "useRpgChatter.ts", W + "RpgTalkSettings.tsx", W + "rpgPresence.ts", W + "rpgTabs.ts"],
         key_files=[W + "rpgChatterPlayer.ts", W + "useRpgChatter.ts", W + "RpgAroundYou.tsx"],
         tests=[W + "rpgChatterPlayer.test.ts", W + "RpgChatter.test.tsx", W + "RpgAroundYou.test.tsx",
                "web/tests/e2e/rpg-chatter.spec.ts"],
         docs=["docs/rpg/design/npc-chatter.md", "docs/rpg/design/ambient-talk.md"],
         invariants=["It never moves the story, takes focus or opens anything, and no line is read to a screen reader.",
                     "A conversation is asked for by this clock alone; the server never starts one."]),
    node("web_gm", "GM, director & Hermes", "client",
         "The game master panel (questions, directions), director quests and their drafts, the author's lore review, "
         "and the Hermes assist and sequence preview.",
         [W + "RpgGameMaster*", W + "RpgDirector*", W + "RpgLoreReviewPanel*", W + "HermesSequencePreview*", W + "RpgHermes*",
          W + "hermesSequence*", W + "hSeqPreviewModel.test.ts", W + "useRpgHermesAssist.ts"],
         docs=["docs/rpg/design/game-master-directions.md", "docs/rpg/design/director-quests.md"]),
    node("web_api", "RPG API client", "client",
         "Typed clients over openapi-fetch; schemas come from api/generated.ts, generated from the gateway's OpenAPI.",
         [W + "api/"], key_files=[W + "api/gateway.ts", W + "api/generated.ts", W + "api/rpgSessionClient.ts",
                                  W + "api/rpgMapActionClient.ts", W + "api/rpgWorldLibraryClient.ts"],
         invariants=["Regenerate web API types in the same change as a route's contract (npm --workspace @omnix/web run api:generate)."]),
]
