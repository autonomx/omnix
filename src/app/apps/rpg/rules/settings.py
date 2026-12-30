"""The campaign's settings (docs/rpg/design/settings.md; owner decisions Q-46 to Q-48). Pure.

The player tunes how the game plays from the play screen's Settings panel: how fast the hero's needs rise, how long
ordinary actions take, how often the roads bring danger and how hard blows land, prices, experience, how hard a try
is, how busy the world is, and how much each person remembers of the hero. Each is a closed choice; a campaign keeps its choices in
``simulation_state.campaign_rules.settings`` and every rule reads them here, a setting not kept reading as its default
(the game as it played before settings). A change is a turn that takes no time (``change``), undone like any other;
a hardcore campaign's settings only get harder. The New Game wizard's difficulty, economy, combat lethality and world
activity choose the settings a campaign starts with (``preset``).

The panel reads them by group (``catalog``): a group may hold presets, each over some of its rows (``PRESETS``: one
choice for one idea, shown as Custom when its rows hold no preset's values), plain rows, and Advanced rows. Presets
are a view: what is stored, and what each setting does, is its own row's value.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import BodyClocked, SettingsChanged, StateChange
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.outcome import RuleOutcome


@dataclass(frozen=True)
class Option:
    value: str
    label: str
    amount: int  # a percentage of the game's own figure; for checks, the difficulty's shift


@dataclass(frozen=True)
class Setting:
    key: str
    group: str
    label: str
    description: str
    options: tuple[Option, ...]
    default: str = "normal"
    harder: int = 1  # 1: a larger amount is harder; -1: a smaller one is; 0: neither (hardcore may change it freely)
    advanced: bool = False  # a tuning row with no preset, in its group's Advanced part (Q-568)
    hint: str = ""  # a few words beside an advanced row's choices, saying what they count
    # the setting this one only matters beside (or several, a space between: any of them): the panel hides it while
    # that one, or every one of them, is Off
    while_on: str = ""

    def option(self, value: str) -> Option | None:
        return next((option for option in self.options if option.value == value), None)


GROUPS: tuple[tuple[str, str], ...] = (("survival", "Survival needs"), ("time", "Time"), ("road", "On the road"),
                                       ("danger", "Danger"), ("fights", "Fights"),
                                       ("economy", "Economy & growth"), ("world", "World"), ("talk", "People talking"), ("party", "Party"))


# How often a kind of encounter comes (Q-89): a share of the game's own chance of it.
_FREQUENCY = (Option("off", "Off", 0), Option("fewer", "Fewer", 50), Option("normal", "Normal", 100),
              Option("more", "More", 150))


NEVER = 10_000  # "Never" as an amount: more days than any campaign lasts, so fewer days reads as harder


def _need(key: str, label: str) -> Setting:
    return Setting(key, "survival", label, f"How fast {label.lower()} rises as you play. Off: it never rises.",
                   (Option("off", "Off", 0), Option("slow", "Slow", 50), Option("normal", "Normal", 100),
                    Option("fast", "Fast", 150)))


SETTINGS: tuple[Setting, ...] = (
    _need("hunger", "Hunger"),
    _need("thirst", "Thirst"),
    _need("fatigue", "Fatigue"),
    # Q-78, Q-80, Q-81 (needs.md): what going without does past critical. A new game starts at Gentle (the
    # value ``mild``).
    Setting("going_without", "survival", "Effects of going without",
            "What hunger, thirst and fatigue past critical do: worn strength, lost health and in the end death "
            "without food or water, and a penalty and a forced sleep when exhausted. Off: they are only labels.",
            (Option("off", "Off", 0), Option("mild", "Gentle", 50), Option("normal", "Normal", 100),
             Option("harsh", "Harsh", 150)), default="mild"),
    Setting("food_days", "survival", "Days to die without food",
            "How long the hero lasts without food. Never: going without wears them down but never kills.",
            (Option("15", "15 days", 15), Option("30", "30 days", 30), Option("45", "45 days", 45),
             Option("never", "Never", NEVER)), default="30", harder=-1),
    Setting("water_days", "survival", "Days to die without water",
            "How long the hero lasts without water. Never: going without wears them down but never kills.",
            (Option("2", "2 days", 2), Option("3", "3 days", 3), Option("5", "5 days", 5),
             Option("never", "Never", NEVER)), default="3", harder=-1),
    # Q-1131 to Q-1135 (after-hollowmere-plan.md, 3): two switches and not one, so meals can be taken from the pack by
    # themselves while no coin is ever spent unasked. ``eats_unasked`` and ``may_buy_meals`` read them.
    Setting("auto_meals", "survival", "Eat and drink by yourself",
            "You eat and drink from what you carry before you go hungry. Off: in town you eat when you say so. On the "
            "road, and while days pass, you always eat from your pack, and your companions eat from it everywhere.",
            (Option("off", "Off", 0), Option("on", "On", 1)), default="on", harder=0, while_on="hunger thirst"),
    Setting("auto_buy_meals", "survival", "Buy food and drink by yourself",
            "In a town you buy a plain meal when you need one, for you and your companions, and keep your rations for "
            "the road. Coin you will owe within the week is left alone. Off: your coin is never spent on food unless "
            "you say so.",
            (Option("off", "Off", 0), Option("on", "On", 1)), default="on", harder=0, while_on="auto_meals"),
    Setting("time_pace", "time", "Time pace",
            "How long ordinary actions take: looking, talking, trading, trying something, the road. Sleeping until "
            "morning and waiting for a set time take as long as they say.",
            (Option("slow", "Slow", 50), Option("normal", "Normal", 100), Option("fast", "Fast", 200)), harder=0),
    # Q-89 (encounters.md): one row for each kind of encounter; the key stays the hostile row's, as it was.
    Setting("road_encounters", "road", "Hostile encounters",
            "How often a dangerous region's creatures, or a hostile band, bar your way in the wild.",
            _FREQUENCY),
    # Q-184 (party.md, 3): a camp in the wild come upon in the night; a companion on watch may see it coming.
    Setting("camp_encounters", "road", "Camp encounters",
            "How often something comes at your camp in the wild at night. A companion keeping watch may see it "
            "coming.", _FREQUENCY),
    Setting("others_fights", "road", "Others' fights",
            "How often you come on others fighting in the wild (a caravan set upon), to join or to stand aside.",
            _FREQUENCY),
    Setting("damage_taken", "danger", "Damage taken", "How hard blows land on you and your companions.",
            (Option("gentle", "Gentle", 75), Option("normal", "Normal", 100), Option("deadly", "Deadly", 125))),
    # Action-points.md, 4 (Q-653): when the hero's turn ends without their saying so. What the player likes, not a
    # difficulty; a turn in which nothing more can be afforded ends by itself either way.
    Setting("end_turn", "fights", "End my turn for me",
            "When your turn in a fight ends by itself. No: when you can do nothing more, or say so. After a blow: your "
            "first blow ends it, so a hero with a sword strikes once where they could strike twice; what is left counts "
            "for defence. When I can't strike again: once the points left don't pay for another blow.",
            (Option("no", "No", 0), Option("after_a_blow", "After a blow", 1),
             Option("no_more_blows", "When I can't strike again", 2)), default="no", harder=0),
    # Ammunition.md, 9 (Q-645): off, nothing is used up or needed, but for a bomb, which is spent like a potion.
    Setting("ammunition", "fights", "Ammunition",
            "Whether your shots are counted. Counted: a bow uses up an arrow a shot, and a thrown weapon itself. Not "
            "counted: nothing is used up, and no ability needs a weapon that shoots.",
            (Option("not_counted", "Not counted", 0), Option("counted", "Counted", 1)), default="counted"),
    # Powers.md, 13: the world's own risks, never its laws nor how a power is found.
    Setting("power_dangers", "fights", "Dangers of power",
            "Whether what powers risk in this world can happen: one that turns on its user, a trail its owner follows, "
            "health paid for power you haven't got. None: a power costs what it costs, and nothing more.",
            (Option("none", "None", 0), Option("as_the_world_says", "As the world says", 1)), default="as_the_world_says"),
    Setting("prices", "economy", "Prices", "What sellers ask, before haggling, trust and scarcity move it.",
            (Option("low", "Low", 85), Option("normal", "Normal", 100), Option("high", "High", 125))),
    Setting("experience", "economy", "Experience", "How much experience quests, fights, discoveries and tries pay.",
            (Option("slow", "Slow", 50), Option("normal", "Normal", 100), Option("fast", "Fast", 150),
             Option("very_fast", "Very fast", 200)), harder=-1),
    # Leisure.md, 2.8: a taste, not a difficulty.
    Setting("coin_wagers", "economy", "Coin wagers",
            "Whether games can be played for coin. Off: people play for nothing, contests ask no fee and pay no coin, and "
            "there is no cheating.",
            (Option("off", "Off", 0), Option("on", "On", 1)), default="on", harder=0),
    Setting("checks", "economy", "Check difficulty",
            "How hard a try is: persuading, sneaking, climbing, picking a lock, searching.",
            (Option("easy", "Easy", -2), Option("normal", "Normal", 0), Option("hard", "Hard", 2))),
    Setting("world_activity", "world", "World activity",
            "How busy the world is: how many events the game master brings a day, and how fast the world's "
            "pressures move.",
            (Option("quiet", "Quiet", 50), Option("standard", "Normal", 100), Option("busy", "Busy", 150)),
            default="standard", harder=0),
    # World-economy.md, section 22: how busy the world's trade is. Not a difficulty: either way in hardcore.
    Setting("economy_activity", "world", "Economy activity",
            "How busy the world's trade is: how many caravan journeys a seller starts in a week, and how often the "
            "seasons and the world's pressures bring a bad harvest, a plague or unrest. The game master's events keep "
            "their own limit.",
            (Option("quiet", "Quiet", 50), Option("standard", "Normal", 100), Option("busy", "Busy", 150)),
            default="standard", harder=0),
    # World-economy.md, section 22: how far prices swing with supply, and how hard the law looks.
    Setting("trade_margins", "economy", "Trade margins",
            "How far a market's prices swing with what it holds: narrow keeps them near their base, wide lets a glut "
            "or a shortage move them far.",
            (Option("narrow", "Narrow", 80), Option("normal", "Normal", 100), Option("wide", "Wide", 150)),
            harder=0),
    Setting("law", "economy", "Law",
            "How hard customs men and the watch look: how hard it is to slip contraband or undeclared goods past a "
            "customs post.",
            (Option("lax", "Relaxed", 50), Option("normal", "Normal", 100), Option("strict", "Strict", 150))),
    # Politics.md, Q-362: how restless the world's polities are. Calm rolls no challenge or secession; Turbulent
    # rolls them half as often again and rests legitimacy at 50, not 60.
    Setting("politics", "world", "Politics",
            "How restless the world's rulers and their people are: Calm, no coups, uprisings or breakaways; Normal; "
            "Turbulent, more of them, and rulers' standing rests lower.",
            (Option("calm", "Calm", 0), Option("usual", "Normal", 100), Option("turbulent", "Turbulent", 150)),
            default="usual", harder=0),
    # Building-and-places.md, 10.2 (Q-956): how much settlements change by themselves. Not a difficulty.
    Setting("settlements_develop", "world", "Settlements develop",
            "How much towns and villages change by themselves: how fast they grow and shrink, what their "
            "councils build, and how often a fire breaks out. Whatever burns or falls is repaired either way. Off: none of "
            "these, and no fire but the game master's.",
            (Option("off", "Off", 0), Option("slow", "Slow", 50), Option("normal", "Normal", 100)),
            default="normal", harder=0),
    # Weather-and-seasons.md, 2.6 (Q-270, Q-282): how much the weather does. Off: described, changing no figure; the
    # calendar's rules (daylight, seasons) stay on either way. A campaign without it reads Off; a new game takes the
    # wizard's difficulty (``preset``).
    Setting("weather", "world", "Weather",
            "How much the weather does to you: heat, rain and cold on your needs and your camps, mud and snow on the "
            "roads, foraging by the season, who is out on the road, and how far fog and rain hide you. Off: the "
            "weather is only described. Darkness and the seasons count either way.",
            (Option("off", "Off", 0), Option("mild", "Gentle", 50), Option("normal", "Normal", 100),
             Option("harsh", "Harsh", 150)), default="off"),
    # Disease-and-medicine.md, section 11 (Q-502): a campaign made before it reads Off; a new game takes it from its
    # difficulty (``preset``).
    Setting("sickness", "world", "Sickness",
            "How much illness and lasting injury there is: outbreaks in towns, wounds that fester, broken bones that "
            "take weeks to mend. Off: only the short upset of bad food or water.",
            (Option("off", "Off", 0), Option("mild", "Mild", 50), Option("normal", "Normal", 100),
             Option("harsh", "Harsh", 150)), default="off"),
    # Living-nature.md, section 4 (Q-1026): a campaign made before it reads Off; a new game takes it from its difficulty.
    Setting("floods_and_wildfires", "world", "Floods and wildfires",
            "How often rivers rise and dry country burns near you. Each gives a day's warning, closes roads while it "
            "lasts and drives creatures out of their grounds.",
            (Option("off", "Off", 0), Option("rare", "Rare", 50), Option("normal", "Normal", 100),
             Option("often", "Often", 200)), default="off"),
    Setting("traveller_encounters", "road", "Travellers",
            "How often you meet travellers in the wild: a pedlar with wares, pilgrims, a courier.", _FREQUENCY,
            harder=0),
    Setting("situation_encounters", "road", "Situations",
            "How often the wild puts something in your way to deal with: a hurt traveller, a flooded ford, a shrine.",
            _FREQUENCY, harder=0),
    Setting("special_encounters", "road", "Game master specials",
            "How often the game master brings an encounter of its own making, shaped from the region's lore.",
            _FREQUENCY, harder=0),
    # Q-93 (main-story.md, 4): how often an untouched story's force gains ground, in campaign days. Fewer is harder.
    Setting("story_pace", "world", "Story pace",
            "How fast a story's adversary moves while you leave its current part untouched. Waits: never.",
            (Option("waits", "Waits", NEVER), Option("slow", "Slow", 3), Option("normal", "Normal", 2),
             Option("fast", "Fast", 1)), harder=-1),
    Setting("story_depth", "world", "How deep stories go",
            "Some quests are a question with another one under it. Kept short, each stops at its first answer.",
            (Option("deep", "As deep as they go", 1), Option("short", "Keep them short", 0)),
            default="deep", harder=0),
    Setting("written_layers", "world", "Deeper questions written in play",
            "The game master may write what lies under a quest's last answer, when you take it up.",
            (Option("off", "Off", 0), Option("on", "On", 1)), default="off", harder=0, advanced=True,
            hint="An experiment: what it writes is uneven"),
    # life-stories.md, 7: it needs the ambitions on as well, which the rule asks (the panel hides it beside one only)
    Setting("life_stories", "world", "Life stories",
            "One person's story, told in chapters as things turn out for them. Needs the world's people to have plans "
            "and ambitions.",
            (Option("off", "Off", 0), Option("on", "On", 1)), default="on", harder=0, while_on="undertakings"),
    # Q-68, Q-73: how many memories of the hero each person keeps (memory.md); lowering it drops nothing until that
    # person next gains a memory. Not a difficulty: a hardcore campaign may change it either way.
    Setting("memory_per_person", "world", "How much each person remembers of you",
            "How many things a person keeps of you. When one is full, the least important memory goes. A "
            "lower number forgets nothing at once: a person's memories are cut when they next gain one.",
            tuple(Option(str(count), str(count), count) for count in (10, 20, 50, 100, 200)), default="50", harder=0,
            advanced=True, hint="memories a person"),
    # party.md, 3 (Q-171): active members besides the hero. Smaller is harder. Lowered below the members travelling,
    # those who joined last wait where they stand (rules/party/waiting.py); nobody is dismissed.
    # party.md, 8: two companions talking among themselves, at a rest or at a journey's end.
    Setting("banter", "talk", "Companion talk",
            "How often your companions talk among themselves when you rest or reach the end of a journey.",
            _FREQUENCY, harder=0),
    # Ambient-talk.md, section 10 (Q-440): the chance a turn at a place brings a conversation within the hero's
    # earshot. Not a difficulty. A campaign made before it reads Off; a new game starts at Normal (``preset``).
    Setting("ambient_talk", "talk", "Talk around you",
            "What you overhear and learn from: how often the people around you say something worth hearing, in Around "
            "you. What you overhear, you know. Off: you learn only by talking to people.",
            (Option("off", "Off", 0), Option("fewer", "Fewer", 25), Option("normal", "Normal", 50),
             Option("more", "More", 75)), default="off", harder=0),
    # party.md, 4 (Q-183): off by default; on, a member down when a fight ends may die of it. Locked on in hardcore.
    Setting("companion_deaths", "party", "Companions can die",
            "Whether a companion brought down in a fight may die of it. Off: they fall unconscious and come round "
            "when the fight is over. A hardcore campaign always has it on.",
            (Option("off", "Off", 0), Option("on", "On", 1)), default="off", harder=1),
    # party.md, 10 (Q-174): romance with the people of the world. Not a difficulty. Off, affection and stages stay
    # where they are; the fields are kept.
    Setting("romance", "party", "Romance",
            "Whether the people you travel with and meet can grow fond of you, and a romance can begin. Someone who "
            "isn't open to it turns flirting away either way.",
            (Option("off", "Off", 0), Option("on", "On", 1)), default="on", harder=0),
    Setting("family", "party", "Family",
            "Whether you can marry, make a home and raise children (family.md). Off, the world's own families still "
            "stand, kin still hear the news, and no child is ever harmed.",
            (Option("off", "Off", 0), Option("on", "On", 1)), default="on", harder=0),
    # living-world.md, section 4 (Q-457): the world's people pair, wed, have children and die of age off-screen. A
    # campaign made before it reads Off; a new game starts On (``preset``). Independent of Family, the hero's own.
    Setting("world_lives", "world", "World lives",
            "Whether the people of the world live their own lives while you are away: they pair, marry, have children "
            "and die of age by the world's own rules. Nobody the story needs, travels with you or is courted by you is "
            "ever taken. Off: nothing new begins, and a child already on the way is still born.",
            (Option("off", "Off", 0), Option("on", "On", 1)), default="off", harder=0),
    # undertakings.md, section 13: how much the world's people get up to on their own, whether the hero is there or
    # not. Off starts no more and lets those under way end; a setting stops what hasn't happened and undoes nothing.
    Setting("undertakings", "world", "What people are up to",
            "Whether the people of the world take things in hand on their own: someone short of coin raises it and "
            "opens a stall, whether or not you are there to see it. Quiet, Standard and Busy say how much goes on at "
            "once. Off: nothing new begins, and what is under way ends.",
            (Option("off", "Off", 0), Option("quiet", "Quiet", 1), Option("standard", "Standard", 2),
             Option("busy", "Busy", 4)), default="standard", harder=0),
    # social-life.md, section 10: whether the world's people meet, grow closer or fall out, and pass on what they know.
    # Off makes no meetings, moves no ties and passes nothing on; the ties written so far stay for talk to use.
    Setting("social", "world", "People's social life",
            "Whether the people of the world have lives with each other: they meet for a drink, call on a friend, "
            "fall out and make up, and tell each other what they have seen. Off: nobody meets but by their day, and "
            "nothing passes from one to another.",
            (Option("off", "Off", 0), Option("on", "On", 1)), default="on", harder=0),
    # npc-lives.md, section 9: whether the world's people want things from life and work toward them. A campaign made
    # before it reads Off; a new game starts On (``preset``). Off begins nothing for an aspiration and changes none;
    # what has begun goes on (jobs, stalls, lessons and their days), and a death still ends what someone wanted.
    Setting("ambitions", "world", "People's ambitions",
            "Whether the people of the world want something from life and work toward it: to learn a trade, find "
            "better work, keep a place of their own, pass on what they know, or make up an old quarrel. Off: nobody "
            "takes up anything new for it, and what has begun goes on.",
            (Option("off", "Off", 0), Option("on", "On", 1)), default="off", harder=0),
    # conduct-and-character.md, section 8: whether what the hero does is counted and shown, on their card and on the
    # last page. Off counts and shows nothing, and the ways a world opens by it stay closed; no one is ever told of it.
    Setting("your_character", "world", "Your character",
            "Whether what you do says something about who you are: mercy, honesty, generosity and loyalty, shown on your "
            "character's card with the deeds behind each word. Nobody in the world is told. Off: nothing is counted or "
            "shown, and a way that asks for it stays closed.",
            (Option("off", "Off", 0), Option("shown", "Shown", 1)), default="shown", harder=0),
    # conduct-and-character.md, section 6: whether a great event may change someone's nature. A campaign made before
    # it reads Off; a new game starts Usual (``preset``). Off changes nobody; what has changed stays changed.
    Setting("people_change", "world", "People can change",
            "Whether what happens to people can change them for good: a robbery makes someone wary, a jail sentence "
            "hardens them, a kindness softens them. Off: nobody changes any further, and who has changed stays so.",
            (Option("off", "Off", 0), Option("rare", "Rare", 1), Option("usual", "Usual", 2)), default="off", harder=0),
    # undertakings.md, section 13: whether the world's people break the law among themselves. Off leaves only the
    # lawful kinds; one already done keeps its act, and the law finishes with it. The hero's own crimes are untouched.
    Setting("crime_among_people", "world", "Crime among the world's people",
            "Whether the people of the world break the law on their own: someone deep in debt may rob a strongbox, and "
            "the watch goes after them. Off: no one plans a crime from now on, and one not yet done is dropped. What "
            "is already done runs its course. Your own crimes aren't affected.",
            (Option("off", "Off", 0), Option("on", "On", 1)), default="on", harder=0),
    # belief-and-culture.md, section 16 (Q-481): how much a world's creeds and cultures ask of the hero. Relaxed
    # (``light``): customs shown and kept, acts of faith open, nothing costs regard; Normal (``usual``): everything;
    # Strict: harsher judging. A campaign made before it reads Relaxed; a new game starts at Normal (``preset``).
    Setting("customs_faith", "world", "Customs and faith",
            "How much the world's beliefs and customs weigh on you. Relaxed: they are shown and kept, and you may keep a "
            "creed, but no one thinks less of you for a broken taboo. Normal: believers judge what they see and hear, "
            "and sacred places have the law behind them. Strict: believers judge harder.",
            (Option("light", "Relaxed", 0), Option("usual", "Normal", 1), Option("strict", "Strict", 2)),
            default="light", harder=1),
    Setting("family_pace", "party", "Family pace",
            "How fast children born to you grow: Brisk, a season to walk and a year to grow up; or Lifelike, by the "
            "world's calendar.",
            (Option("brisk", "Brisk", 0), Option("lifelike", "Lifelike", 1)), default="brisk", harder=0,
            while_on="family"),
    Setting("party_size", "party", "Party size",
            "How many companions travel with you, besides you. Lowering it leaves those who joined last waiting "
            "where you are; members told to wait don't count.",
            tuple(Option(str(count), str(count), count) for count in (2, 3, 4, 5)), default="3", harder=-1),
)
BY_KEY: dict[str, Setting] = {setting.key: setting for setting in SETTINGS}
DEFAULTS: dict[str, str] = {setting.key: setting.default for setting in SETTINGS}


@dataclass(frozen=True)
class Choice:
    value: str
    label: str
    rows: dict[str, str]  # every one of the preset's rows, at the value this choice gives it


@dataclass(frozen=True)
class Preset:
    """One control over several rows of a group (plan takes-inspector-pacing-settings.md, 4.2; Q-565, Q-566)."""
    key: str
    group: str
    label: str
    description: str
    choices: tuple[Choice, ...]

    @property
    def rows(self) -> tuple[str, ...]:
        return tuple(self.choices[0].rows)

    def held(self, now: Mapping[str, str]) -> str:
        """The choice whose every row the campaign holds, or ``CUSTOM``."""
        return next((choice.value for choice in self.choices
                     if all(now[key] == value for key, value in choice.rows.items())), CUSTOM)


CUSTOM = "custom"


def _needs(value: str, label: str, rate: str, without: str, food: str, water: str) -> Choice:
    return Choice(value, label, {"hunger": rate, "thirst": rate, "fatigue": rate, "going_without": without,
                                 "food_days": food, "water_days": water})


def _frequency(*rows: str) -> tuple[Choice, ...]:
    return tuple(Choice(option.value, option.label, dict.fromkeys(rows, option.value)) for option in _FREQUENCY)


PRESETS: tuple[Preset, ...] = (
    Preset("needs", "survival", "Needs",
           "How much hunger, thirst and tiredness ask of you: how fast they rise, and what going without does.",
           (_needs("off", "Off", "off", "off", "never", "never"), _needs("gentle", "Gentle", "slow", "mild", "30", "3"),
            _needs("normal", "Normal", "normal", "mild", "30", "3"),
            _needs("harsh", "Harsh", "fast", "harsh", "30", "3"))),
    # Two presets, not one: a hardcore campaign's dangers only get more, and its meetings may change either way.
    Preset("road_danger", "road", "Danger on the way",
           "How often the wild turns on you: creatures and bands on the road, something at your camp, others' fights.",
           _frequency("road_encounters", "camp_encounters", "others_fights")),
    Preset("road_meetings", "road", "Meetings on the way",
           "How often you meet someone or something to deal with: travellers, situations, the game master's own.",
           _frequency("traveller_encounters", "situation_encounters", "special_encounters")),
)
# The game master's events a day by world activity (rules/direction.py; standard was its one limit).
EVENTS_PER_DAY = {"quiet": 1, "standard": 3, "busy": 5}

# The New Game wizard's choices as the settings they start a campaign with (Q-48); a choice not named keeps Normal.
_DIFFICULTY = {"story": {"hunger": "slow", "thirst": "slow", "fatigue": "slow", "road_encounters": "fewer",
                         "camp_encounters": "fewer",
                         "others_fights": "fewer", "checks": "easy"},
               "harsh": {"hunger": "fast", "thirst": "fast", "fatigue": "fast", "road_encounters": "more",
                         "camp_encounters": "more",
                         "others_fights": "more", "checks": "hard", "going_without": "harsh"}}  # Q-81: the rest start at Gentle
_ECONOMY = {"relaxed": {"prices": "low"}, "strict": {"prices": "high"}}
_LETHALITY = {"safe": {"damage_taken": "gentle"}, "deadly": {"damage_taken": "deadly"}}
_ACTIVITY = {"quiet": {"world_activity": "quiet"}, "living_world": {"world_activity": "busy"}}


# A new game's weather and sickness by its difficulty (weather-and-seasons.md, 2.6); a campaign made before it reads Off.
_WEATHER = {"story": "mild", "normal": "normal", "harsh": "harsh"}
_DISASTERS = {"story": "rare", "normal": "normal", "harsh": "often"}


def preset(*, difficulty: str = "normal", economy: str = "normal", lethality: str = "normal",
           world_activity: str = "standard", new_game: bool = False) -> dict[str, str]:
    """The settings a campaign starts with, from the New Game wizard's choices. ``new_game``: a campaign begun now,
    which takes its weather from the difficulty, its talk around the hero at Normal and the world's lives On (an older
    campaign given its settings by an upgrade keeps them Off)."""
    weather = ({"weather": _WEATHER.get(difficulty, "normal"), "ambient_talk": "normal", "world_lives": "on",
                "customs_faith": "usual", "ambitions": "on", "people_change": "usual",
                "sickness": _WEATHER.get(difficulty, "normal"),
                "floods_and_wildfires": _DISASTERS.get(difficulty, "normal")}
               if new_game else {})
    return {**DEFAULTS, **_DIFFICULTY.get(difficulty, {}), **_ECONOMY.get(economy, {}),
            **_LETHALITY.get(lethality, {}), **_ACTIVITY.get(world_activity, {}), **weather}


def _hardcore(simulation: Mapping[str, Any]) -> bool:
    return _d(_sections.campaign_rules_of(simulation)).get("hardcore") is True


def settings(simulation: Mapping[str, Any]) -> dict[str, str]:
    """Every setting's value for the campaign: its own, or the default for one it does not keep (or keeps wrong)."""
    kept = _d(_d(_sections.campaign_rules_of(simulation)).get("settings"))
    held = {setting.key: (value if setting.option(value := _s(kept.get(setting.key))) else setting.default)
            for setting in SETTINGS}
    return {**held, **_HARDCORE_LOCKED} if _hardcore(simulation) else held


def setting_of(simulation: Mapping[str, Any], key: str) -> str:
    """One setting's value, as ``settings`` gives it (a turn asks for one of them some eighty times)."""
    if key in _HARDCORE_LOCKED and _hardcore(simulation):
        return _HARDCORE_LOCKED[key]
    value = _s(_d(_d(_sections.campaign_rules_of(simulation)).get("settings")).get(key))
    return value if BY_KEY[key].option(value) else BY_KEY[key].default


def companions_can_die(simulation: Mapping[str, Any]) -> bool:
    """Whether a member down when a fight ends may die of it (party.md, 4, Q-183)."""
    return setting_of(simulation, "companion_deaths") == "on"


def romance_on(simulation: Mapping[str, Any]) -> bool:
    """Whether affection moves and a romance may begin or go on (party.md, 10)."""
    return setting_of(simulation, "romance") == "on"


def end_turn(simulation: Mapping[str, Any]) -> str:
    """When the hero's turn in a fight ends for them: ``no``, ``after_a_blow`` or ``no_more_blows``."""
    return setting_of(simulation, "end_turn")


def ammunition_counted(simulation: Mapping[str, Any]) -> bool:
    """Whether the hero's shots are counted (ammunition.md, 9)."""
    return setting_of(simulation, "ammunition") == "counted"


def power_dangers(simulation: Mapping[str, Any]) -> bool:
    """Whether a power's risks can happen (powers.md, 13)."""
    return setting_of(simulation, "power_dangers") != "none"


def eats_unasked(simulation: Mapping[str, Any]) -> bool:
    """Whether the hero eats and drinks by themselves in town too (after-hollowmere-plan.md, 3)."""
    return setting_of(simulation, "auto_meals") == "on"


def may_buy_meals(simulation: Mapping[str, Any]) -> bool:
    """Whether a meal or a drink may be bought without being asked for. The one reader of the setting: while the hero
    doesn't eat by themselves, it isn't read at all, whatever it was left at."""
    return eats_unasked(simulation) and setting_of(simulation, "auto_buy_meals") == "on"


def coin_wagers(simulation: Mapping[str, Any]) -> bool:
    """Games and contests are played for coin (leisure.md, 2.8)."""
    return setting_of(simulation, "coin_wagers") == "on"


def family_on(simulation: Mapping[str, Any]) -> bool:
    """Whether the hero may marry, make a home and raise children (family.md, section 11)."""
    return setting_of(simulation, "family") == "on"


def amount(simulation: Mapping[str, Any], key: str) -> int:
    setting = BY_KEY[key]
    chosen = setting.option(setting_of(simulation, key))
    return chosen.amount if chosen else 0


def scaled(simulation: Mapping[str, Any], key: str, value: int, *, roll_key: str) -> int:
    """``value`` at the setting's percentage; a fraction left over is a whole one on a seeded chance its size, so
    a slow need (half of 1 a turn) rises on about every other turn, and on the same turns in a replay."""
    from app.apps.rpg.rules.fight_core import deterministic_roll

    percent = amount(simulation, key)
    if percent == 100 or value <= 0:
        return value
    whole, rest = divmod(value * percent, 100)
    return whole + (1 if rest and deterministic_roll(f"setting.{key}|{roll_key}", 1, 100) <= rest else 0)


def paced_minutes(simulation: Mapping[str, Any], minutes: int) -> int:
    """An ordinary action's minutes at the campaign's time pace (at least one, for one that takes any)."""
    percent = amount(simulation, "time_pace")
    if percent == 100 or minutes <= 0:
        return minutes
    return max(1, (minutes * percent + 50) // 100)


def percent_of(simulation: Mapping[str, Any], key: str, value: int, *, least: int = 1) -> int:
    """``value`` at the setting's percentage, rounded, and at least ``least`` (a blow that lands still hurts)."""
    percent = amount(simulation, key)
    if percent == 100 or value <= 0:
        return value
    return max(least, (value * percent + 50) // 100)


def check_shift(simulation: Mapping[str, Any]) -> int:
    """What the campaign's check difficulty adds to every try's difficulty."""
    return amount(simulation, "checks")


def memory_per_person(simulation: Mapping[str, Any]) -> int:
    """How many memories of the hero each person keeps (Q-68): 50 unless the campaign chose otherwise."""
    return amount(simulation, "memory_per_person")


def story_pace_days(simulation: Mapping[str, Any]) -> int:
    """Every how many campaign days an untouched story's force gains ground (main-story.md, 4); ``NEVER``: it waits."""
    return amount(simulation, "story_pace")


def undertakings(simulation: Mapping[str, Any]) -> str:
    """What people are up to (undertakings.md, section 13): ``off``, ``quiet``, ``standard`` or ``busy``."""
    return setting_of(simulation, "undertakings")


def ambitions(simulation: Mapping[str, Any]) -> bool:
    """Whether the world's people take up and change what they want from life (npc-lives.md, section 9)."""
    return setting_of(simulation, "ambitions") == "on"


def your_character(simulation: Mapping[str, Any]) -> bool:
    """Whether the hero's conduct is counted and shown (conduct-and-character.md, section 8)."""
    return setting_of(simulation, "your_character") == "shown"


def people_change(simulation: Mapping[str, Any]) -> str:
    """Whether great events change people (conduct-and-character.md, section 6): ``off``, ``rare`` or ``usual``."""
    return setting_of(simulation, "people_change")


def social(simulation: Mapping[str, Any]) -> bool:
    """Whether the world's people have lives with each other (social-life.md, section 10)."""
    return setting_of(simulation, "social") == "on"


def story_depth(simulation: Mapping[str, Any]) -> str:
    """``deep``, or ``short``: a quest's first question only, and no loose ends (deep-quests.md, 8)."""
    return setting_of(simulation, "story_depth")


def written_layers(simulation: Mapping[str, Any]) -> bool:
    """Whether a quest's deeper layers may be written in play (deep-quests.md, 5; off until Q-843 is answered)."""
    return setting_of(simulation, "written_layers") == "on"


def life_stories(simulation: Mapping[str, Any]) -> bool:
    """Whether a life story may open (life-stories.md, section 7); see ``rules/life_stories/turns.on``."""
    return setting_of(simulation, "life_stories") == "on"


def crime_among_people(simulation: Mapping[str, Any]) -> bool:
    """Whether the world's people plan crimes among themselves (undertakings.md, section 13)."""
    return setting_of(simulation, "crime_among_people") == "on"


def events_per_day(simulation: Mapping[str, Any]) -> int:
    return EVENTS_PER_DAY.get(settings(simulation)["world_activity"], EVENTS_PER_DAY["standard"])


class Changed(RuleOutcome):
    """What a setting changed did."""


def _said(setting: Setting, value: str) -> str:
    chosen = setting.option(value)
    return f"{setting.label} {chosen.label if chosen else value}"


def change(simulation: Mapping[str, Any], requested: Mapping[str, Any]) -> Changed:
    """The settings the player asked for, as a change, and the game's line saying so. Refused: a setting or value
    the game does not have, nothing different from now, or, in a hardcore campaign, any setting made easier."""
    now = settings(simulation)
    wanted: dict[str, str] = {}
    for key, value in dict(requested).items():
        setting = BY_KEY.get(_s(key))
        if setting is None or setting.option(_s(value)) is None:
            return Changed(lines=[f"There is no such setting: {_s(key)} {_s(value)}."], refused=True)
        if now[setting.key] != _s(value):
            wanted[setting.key] = _s(value)
    if not wanted:
        return Changed(lines=["The settings are already so."], refused=True)
    if _hardcore(simulation):
        spared = [BY_KEY[key] for key, value in wanted.items() if value in {"off", "never"} and key in _NEVER_SPARED]
        if spared:  # Q-78: a hardcore hero is never spared going without, whatever it was set to before
            named = ", ".join(setting.label.lower() for setting in spared)
            return Changed(lines=[f"A hardcore campaign cannot turn off {named}."], refused=True)
        easier = [BY_KEY[key] for key, value in wanted.items()
                  if BY_KEY[key].harder and (_amount(BY_KEY[key], value) - _amount(BY_KEY[key], now[key]))
                  * BY_KEY[key].harder < 0]
        if easier:
            named = ", ".join(setting.label.lower() for setting in easier)
            return Changed(lines=[f"A hardcore campaign's settings only get harder ({named})."], refused=True)
    ordered = {setting.key: wanted[setting.key] for setting in SETTINGS if setting.key in wanted}
    said = ", ".join(_said(BY_KEY[key], value) for key, value in ordered.items())
    changed: list[StateChange] = [SettingsChanged(settings=ordered)]
    waits, told = _waits(simulation, changed)
    if waits and _d(_sections.combat_state_of(simulation)).get("active") is True:
        return Changed(lines=["The party can be made smaller when the fight is over."], refused=True)
    return Changed(changes=[*changed, *_held_short(simulation, changed), *waits],
                   lines=[f"Settings changed: {said}.", *told])


def _waits(simulation: Mapping[str, Any], changed: list[StateChange]) -> tuple[list[StateChange], list[str]]:
    """A party size lowered below those travelling: the last to join wait here (party.md, 3). Decided here, with
    the setting, since a settings turn leads to nothing else."""
    from app.apps.rpg.rules.party.waiting import overflow

    if not any("party_size" in change.settings for change in changed if isinstance(change, SettingsChanged)):
        return [], []
    return overflow(_sections.simulation_state_of(reduce({"simulation_state": dict(simulation)}, changed)[0]),
                    changed)


def _held_short(simulation: Mapping[str, Any], changed: list[StateChange]) -> list[StateChange]:
    """Fewer days without food or water never kill at once (needs.md): going without's count is held where the new
    span's health drain starts."""
    from app.apps.rpg.rules import survival

    after = _sections.simulation_state_of(reduce({"simulation_state": dict(simulation)}, changed)[0])
    body = survival.body_of(simulation)
    held = dict(body["deprived"])
    for need in survival.WITHOUT:
        span_minutes, never = survival.span(after, need)
        drain_from = span_minutes * survival.DRAIN_FROM[need] // 1000
        if not never and held[need] > drain_from:
            held[need] = drain_from
    if held == body["deprived"]:
        return []
    return [BodyClocked(deprived=held, recovering=dict(body["recovering"]), awake_minutes=int(body["awake_minutes"]))]


_NEVER_SPARED = frozenset({"going_without", "food_days", "water_days", "camp_encounters", "companion_deaths"})
_HARDCORE_LOCKED = {"companion_deaths": "on"}  # what a hardcore campaign holds, whatever it keeps (Q-183)


def _amount(setting: Setting, value: str) -> int:
    chosen = setting.option(value)
    return chosen.amount if chosen else 0


def _shown(setting: Setting, now: Mapping[str, str]) -> dict[str, Any]:
    return {"key": setting.key, "label": setting.label, "description": setting.description,
            "value": now[setting.key], "default": setting.default, "harder": setting.harder,
            "advanced": setting.advanced, "hint": setting.hint, "while_on": setting.while_on,
            "options": [{"value": option.value, "label": option.label} for option in setting.options]}


def _shown_preset(preset: Preset, simulation: Mapping[str, Any], now: Mapping[str, str]) -> dict[str, Any]:
    """A preset with the choice the campaign holds, and for each choice the line ``change`` would refuse it with."""
    held = preset.held(now)

    def refused(choice: Choice) -> str:
        if choice.value == held:
            return ""
        answer = change(simulation, choice.rows)
        return " ".join(answer.lines) if answer.refused else ""

    return {"key": preset.key, "label": preset.label, "description": preset.description, "value": held,
            "rows": list(preset.rows),
            "options": [{"value": choice.value, "label": choice.label, "settings": dict(choice.rows),
                         "refused": refused(choice)} for choice in preset.choices]}


def catalog(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The settings as the play screen's panel shows them: by group, its presets and every one of its settings, each
    with its options and the campaign's value. A preset's rows show under its Custom; advanced ones under Advanced."""
    now = settings(simulation)
    return {
        "hardcore": _hardcore(simulation),
        "groups": [{"id": group, "label": label,
                    "presets": [_shown_preset(preset, simulation, now) for preset in PRESETS if preset.group == group],
                    "settings": [_shown(setting, now) for setting in SETTINGS if setting.group == group]}
                   for group, label in GROUPS],
    }


PARTY_SIZE = 3  # members besides the hero (party.md, section 3): the setting's default


def party_size(simulation: Mapping[str, Any]) -> int:
    """How many active members the party holds besides the hero: the campaign's ``party_size`` setting."""
    return amount(simulation, "party_size") or PARTY_SIZE


__all__ = ["BY_KEY", "CUSTOM", "DEFAULTS", "EVENTS_PER_DAY", "GROUPS", "NEVER", "PARTY_SIZE", "PRESETS",
           "SETTINGS", "Changed", "Choice", "Option", "Preset", "Setting", "ambitions", "amount", "catalog",
           "change", "check_shift", "coin_wagers", "companions_can_die", "crime_among_people", "eats_unasked", "events_per_day",
           "family_on", "life_stories", "may_buy_meals", "memory_per_person", "paced_minutes", "party_size", "people_change",
           "percent_of", "preset", "romance_on", "scaled", "settings", "social", "story_depth", "story_pace_days",
           "undertakings", "written_layers", "your_character"]
