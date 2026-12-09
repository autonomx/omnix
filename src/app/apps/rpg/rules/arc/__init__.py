"""A campaign's story threads: the main story and the threads beside it (docs/rpg/design/main-story.md).

``threads`` reads the ``arc`` section; ``acts`` folds an act and a premise's first call; ``clock`` is the daily step
(the world tick's) and folds a force move; ``turn`` is what a turn means for the threads (a consequence owner);
``choices`` is the player's own arc turns (the ``story_arc`` mechanic) and folds a sequel; ``growth`` weaves a story
into a thread and grows one from a finished story; ``setup`` begins a campaign's main story at its creation.
"""
