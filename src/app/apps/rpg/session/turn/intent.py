"""Step 2 (evolution roadmap EV-9; RQ-3.2): the intent call reads every typed line.

No code reads the player's words. One structured call returns ranked readings, each a family the pipeline runs and
what in the scene it is aimed at, with the typed slots the rules need (how many, how long, how to rest, the topics a
line asks a person about, the quest step it answers, and the rest of ``rules/intent/reading.ReadingSlots``); or, when
the line is unclear, the one question to ask. The planner keeps only what it can carry out: a family it runs, a target
that is really here of a kind that family takes, and each slot checked against the scene and the rules (an unknown
slot is dropped, never guessed). The best reading is planned; when two stay close, the turn asks which was meant; when
none is left, the turn is a free action (``act``: the attempt told, no rule's change). With no model, or none in time,
there is no reading, and only the cards the game offers run (RQ-8.8).
"""
from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from typing import Any, Mapping

from pydantic import ValidationError

from app.apps.rpg.foundation.model_records import attach_outcome, model_call
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.narration.world_data import RULE as WORLD_DATA_RULE, world_prompt
from app.apps.rpg.rules.contracts import CHECK_KINDS as _CHECK_KINDS
from app.apps.rpg.rules.intent.reading import STATUS_TOPICS, IntentCandidate, ReadingSlots, SceneView
from app.apps.rpg.rules.undertakings.moves import is_asking
from app.prompts import prompt_template

logger = logging.getLogger(__name__)
INTENT_TIMEOUT_SECONDS = 10.0
TRUSTED = 0.5  # a reading below this is no reading
CLOSE = 0.15  # two readings within this of each other: ask which was meant

# Each family the pipeline runs, what it means, and the kinds of thing it is aimed at ("" when at nothing).
FAMILIES: dict[str, tuple[str, frozenset[str]]] = {
    "look": ("look around, or at something", frozenset({"", "person", "creature", "item", "place", "spot"})),
    "move": ("go to a place (check sneak: go in unseen, where the hero may not be)", frozenset({"place"})),
    "talk": ("speak to someone, or ask them something", frozenset({"", "person"})),
    "buy": ("buy something on offer", frozenset({"", "offer", "item"})),
    "sell": ("sell something carried", frozenset({"item"})),
    "attack": ("attack someone or something", frozenset({"", "person", "creature"})),
    "flee": ("break away from a fight", frozenset({""})),
    "defend": ("guard, hold back or end the turn in a fight; aimed at one of the party, guard them", frozenset({"", "person"})),
    "take": ("pick something up", frozenset({"item"})),
    "drop": ("put something carried down", frozenset({"item"})),
    "give": ("give something carried to someone here", frozenset({"item"})),
    "use_item": ("use something carried, or throw a bomb, a flask or a thrown weapon at a foe (aimed at what is thrown; "
                 "second_target_id: the foe)", frozenset({"", "item"})),
    "equip": ("wear or wield something carried; draw a weapon or take it in hand, in a fight too", frozenset({"item"})),
    "unequip": ("take off something worn", frozenset({"item"})),
    "rest": ("rest or sleep", frozenset({""})),
    "wait": ("let time pass", frozenset({""})),
    "quest": ("take on a quest offered", frozenset({"quest"})),
    "practice": ("practise a skill", frozenset({"skill"})),
    "party": ("invite someone into the party, or part ways (parting); a romance with them (romance); a marriage, a home or a child with them (kin), or a home of the hero's own here (kin home, aimed at no one)",
              frozenset({"person"})),
    "order": ("give a companion a standing order", frozenset({"person"})),
    "status": ("ask how the hero stands: their health, level, what they carry, quests or skills",
               frozenset({""})),
    "ability": ("use one of the hero's abilities", frozenset({"ability"})),
    "grow": ("spend the hero's growth points (a skill's rank, an ability, an attribute), or ask someone here to "
             "install or remove an augment, to retrain the hero (respec) or to teach them a power (learn)", frozenset({""})),
    "explore": ("search the area around for what is hidden, explore the land, go deeper in; or hunt for a creature "
                "to fight (hunt), aimed at it when the line names one; or read the sky for what the weather will do "
                "(forecast; glancing up with no thought of the weather is look)", frozenset({"", "creature"})),
    "provision": ("look for food or water in the wild (hunt, fish, gather, find a stream), fill a waterskin, boil "
                  "water clean, or gather materials at a mine or in a forest (dig ore, cut wood) to sell or craft with",
                  frozenset({""})),
    "ride": ("do something with a ride of the hero's (a horse, a cart, a bike, a car): park it here, take it back "
             "from where it is parked, pour fuel or charge into its tank (fill), or hire it for longer (extend), aimed "
             "at the ride when the line names one; riding or driving somewhere is move", frozenset({"", "item"})),
    "work": ("work for pay here: take on hands' work, a few hours' labour or a day's (quantity: the hours)",
             frozenset({""})),
    "craft": ("make an item from the trade goods the hero carries, at a forge, workbench or table here: aimed at the "
              "thing to make (an offer here like it, or a thing carried)", frozenset({"item", "offer"})),
    "lend": ("borrow money from a lender here (aimed at them), pay a debt back, or lend money to someone here (aimed "
             "at them; when SCENE lists lending toward a trouble of theirs, it is undertaking); finance says which, "
             "money the amount the line names, quantity the days of a loan the hero makes", frozenset({"", "person"})),
    "own": ("property and business: rent a room by the week or a house by the month (a night's bed is bought from the "
            "innkeeper: buy), buy a house, stall or workshop, stock the hero's stall with "
            "goods carried (aimed at them), set its margin (quantity: the percent), draw its takings, sell a holding or "
            "give up a rented one, "
            "keep something carried at the hero's room or house or fetch it back (aimed at it), put money into a "
            "seller here (stake, aimed at them) or cash a stake; holding says which, money the amount",
            frozenset({"", "item", "person", "offer"})),
    "wayside": ("deal with an encounter on the road: pay the toll a band asks, help one side of a fight here (aimed at "
                "one of that side) or someone in trouble, stand aside, try what the situation asks, or go on your way; "
                "or go around what a companion scouting ahead spotted",
                frozenset({"", "person"})),
    "check": ("try something risky: persuade, intimidate, deceive, haggle, sneak, climb, pick a lock (a place's door "
              "or a strongbox), recall lore, search (a spot in SCENE when the line names one: a workbench, a locker, "
              "somebody's case), notice", frozenset({"", "person", "creature", "item", "place", "strongbox", "spot"})),
    "pay": ("pay what someone here asks of the hero, aimed at that ask (a witness's price for keeping quiet is one)",
            frozenset({"ask"})),
    "steal": ("steal: pick a person's pocket (aimed at them), take something on offer here without paying (aimed at "
              "the offer or the thing), take what lies here that is someone else's (aimed at it), or rob a strongbox "
              "(aimed at it)", frozenset({"person", "offer", "item", "strongbox"})),
    "law": ("deal with the law, aimed at one of its choices listed in SCENE: pay the fines, turn yourself in, go "
            "quietly or bribe a guard at an arrest; surrender to or bribe bounty hunters; in the cells, wait out the "
            "day, serve the rest, ask for a hearing, pay bail, pick the lock, slip past the turnkey, pay them, talk or lie "
            "them round, or ask a companion for help getting out; break into the evidence chest; give yourself "
            "up to the court on your day; before the court, plead guilty, speak for yourself, tell it a lie, argue "
            "from the law, question a witness, call somebody, offer the judge money or hear the finding; speak for "
            "or against somebody else at their hearing; read the wanted board, take in a wanted "
            "person who yielded, hand them over, or claim a reward", frozenset({"law"})),
    "broker": ("deal with a broker of paid work (a guild, a fixer, a notice board), aimed at one of its choices listed "
               "in SCENE: look at its board, join or leave it, take a job posted there, report a job done, collect "
               "what is owed; accepting a job still on a board is taking it there", frozenset({"broker"})),
    "politics": ("work on a polity's government, aimed at one of its choices listed in SCENE: petition an office "
                 "holder on an issue, call in a holder's favour or bribe them for a vote, back a person for a "
                 "vacant office, or buy a person's shares of a corporation; take or stand for an office, ask a ruler "
                 "for a fief, decide a matter at court or order the steward, fight or command in a battle, scout, sally "
                 "or open a gate at a siege, or found a rule of their own", frozenset({"politics"})),
    "word": ("tell the people here something about a deed, aimed at one of its choices listed in SCENE: say a deed "
             "they talk of was yours, tell one of yours grander, deny one, tell them of a deed you claim (a tale), "
             "pass on word they haven't heard, or pay the crier to cry it", frozenset({"word"})),
    "rite": ("an act of faith, aimed at one of its choices listed in SCENE: pray, make an offering (the coin it names "
             "in the money slot), attend a service, be initiated into a faith, renounce one's faith, confess, accept "
             "the penance asked, set out on a pilgrimage, take sanctuary, or attend a funeral held here",
             frozenset({"rite"})),
    "undertaking": ("a hand in what someone here is up to, aimed at one of its choices listed in SCENE (by the choice's "
                    "own id, never the person's): ask to be let "
                    "in on it, lend a hand with a part of it or do that part so it fails, advise doing it a night "
                    "later or earlier, ask someone about it, warn the one it would land on, tell the watch of it, "
                    "talk one of them out of it, see to what it is for, tell one of them what you know of it, answer "
                    "what one of them holds against you, or leave it; or give or lend someone here coin toward a "
                    "trouble of theirs, when SCENE lists that very choice (the sum in the money slot; giving is never "
                    "a loan to be paid back). What HERO's plans hold is what those choices speak of: a line about the "
                    "plan or the job that fits a choice is that choice, before talk, party, explore or act",
                    frozenset({"undertaking"})),
    "build": ("a building being mended, rebuilt or put up, aimed at one of its choices listed in SCENE: work on it for "
              "some hours, give coin (in the money slot) or goods to it, pay for a hurt building to be repaired (the "
              "money slot when a sum is named), give up one the hero pays for, ask about plots to build on, or have a "
              "house, workshop or stall built, a room added to a building of the hero's or the building taken down, "
              "found on the map or left alone (the plot or building it names; the "
              "first of its kind when it names none), or give the settlement a granary, wall, watch house, market hall, "
              "bridge, school or infirmary of its own; other work for wages is work",
              frozenset({"build"})),
    "burn": ("set fire to the building the hero is in (aimed at it, or at nothing), to burn it or burn it down; lighting "
             "a lamp or a campfire, or burning a thing or a person, is something else", frozenset({"", "place"})),
    "stealth": ("cover who the hero is or show their own face again, aimed at one of its choices listed in SCENE: "
                "pull up a hood, dress as somebody, make up one's face, take the guise off, hide here, or come out of "
                "hiding; or follow someone unseen to wherever they go next, aimed at that person; or get out somebody who is "
                "held here, aimed at one of its choices listed in SCENE: pay their price, talk or threaten those who "
                "hold them, say they are to be moved, open the lock, or fight for them",
                frozenset({"stealth", "person"})),
    "settle": ("close a matter the hero has found out about, aimed at one of its choices listed in SCENE: settle a "
               "quest one of those ways, let a question lie, or look into what never added up; only when the line "
               "plainly does that and names or fits one choice: telling somebody, asking them, accusing them or "
               "wondering aloud is talk, even when it is about the same matter", frozenset({"matter"})),
    "treat": ("care for someone hurt or ill (the hero themself when aimed at no one): dress a wound, set a broken "
              "limb, nurse the sick, give a remedy, or look them over for what ails them; also asking a healer here to "
              "do it", frozenset({"", "person"})),
}
CHECK_KINDS = frozenset(_CHECK_KINDS)  # the checks the rules resolve (rules/checks.py)
# Readings of a line that asks or supposes rather than does: an answer, the hero's standing, a look at what is here.
_ASKING = frozenset({"talk", "status", "look"})
_PROMPT = prompt_template(
    "rpg.turn_intent.readings", "49",
    "Read what the player means, as up to three readings, most likely first. Each is one of FAMILIES and, when it is "
    "aimed at something, the id of a thing in SCENE (never one that is not listed). Reply with JSON only: "
    "{{\"readings\": [{{\"family\": \"...\", \"target_id\": \"...\", \"second_target_id\": \"...\", \"check\": \"...\", "
    "\"confidence\": 0.0, \"asks\": false, \"slots\": {{}}}}], \"question\": \"\"}}. "
    "second_target_id is the person here a thing is given to, the seller bought from, or the buyer sold to; for an "
    "order, whom the companion is to guard, or the foe they are to strike (\"Dace, guard Ines\", \"Ines, shoot the "
    "archer\"), or whom or what a power of theirs is for; for something thrown, the foe it is thrown at; for "
    "treat, the healer here who is asked to do it (never the one treated: that is target_id, left out when it is the "
    "hero); for build, the thing of the hero's given to the work; for an ability, the foe, the companion it mends, the person it reads, or the door, strongbox or ward it opens; an ability "
    "with a working in SCENE is hours of work: seek is for the person or thing the line would have found, here or "
    "not; open, for the ward; mend, for the companion or the hero's broken ride; ward guards the camp, for nothing. "
    "asks is true when the line asks or supposes (\"what would happen if...\", \"can I...?\") rather than does. "
    "slots hold only what the line says: quantity (a number; of a loan the hero makes, for lend or undertaking, the days "
    "until it is paid back), bundles (true when that number counts bundles, boxes or "
    "quivers of ammunition and not the shots: \"two bundles of arrows\", never \"20 arrows\"), everything (true: all of them; for "
    "own, only when the line says a building is bought or sold as it stands, damage and all), wait_minutes, or "
    "until_hour (0-23) with tomorrow, rest (while, sleep or camp), status (of STATUS_TOPICS), order (of ORDERS, or the "
    "order HERO lists for a companion's power the line asks them to use: \"Ines, put them out\"), "
    "parting (true: leaving the party), choice (of LEVEL_CHOICES), topics (the ids of what a line asks the person "
    "about: their topics in SCENE, or a place, group, person or thing in SCENE), step (from the person's steps in "
    "SCENE, only when the line plainly does what that step asks), pledge (true only when the hero plainly promises "
    "to help the person with one of the topics read: \"I'll help you get your home back\"), and weakness (of the "
    "target's weaknesses in SCENE, when an attack uses it), and provision (forage_food, forage_water, fill, boil or gather, for "
    "the provision family), and hunt (true: the hero hunts or lures out a creature to fight, for the explore family; "
    "hunting for food is provision), and forecast (true: the hero reads the sky or asks themself what the weather "
    "will do, for the explore family; asking a person about it is talk), and wayside (pay, help, stand_aside, try, go_on or go_around, for the wayside "
    "family), "
    "and treatment (dress, set, nurse, dose or examine, for the treat family) with ailment (the illness or the limb, as "
    "the line names it), "
    "and ride_act (park, take, fill, extend or repair (a broken ride mended), for the ride family), and by (for move: how the hero goes, as the line words it: walk, a ride (\"the horse\", \"drive\", \"my "
    "bike\") or a line (\"the ferry\", \"a cab\", \"the night train\"); leave it out when the line names no means), "
    "and trip (go_on, rejoin or give_up, for the move family when the hero goes on with, rejoins or gives up the "
    "passage they hold on a coach, ship, train or the like; leave target_id out unless a place is named), "
    "and fight_move (for an attack in a fight: close_in to step up to a foe without a blow, charge to rush it and "
    "strike, fall_back for the party stepping back out of reach while still fighting, which is not fleeing, step_clear "
    "for the hero alone slipping out of their reach, keep_striking for striking or shooting as often as they can this "
    "turn, reload for loading the weapon in hand again, aimed at nothing; leave it out for a plain blow or a shot), and ultimatum (keep or refuse, for a party reading aimed at a companion: the "
    "hero's answer when two companions ask them to choose between them), and romance (ask or part, for a party "
    "reading aimed at a person: ask is the hero asking them for more between them, to court them or to make a vow "
    "(\"will you be mine?\", \"marry me\"); part is the hero ending a romance with them; a flirt is talk with a "
    "manner, never romance), and kin (for a party reading aimed at a person: wed to ask a partner to marry, "
    "end_marriage to end a marriage with a spouse, home to make a home here (aimed at the partner whose home it "
    "is; aimed at no one when the hero makes this house or room of their own their home), keep_home to ask a spouse to "
    "keep the home while the hero travels, child to ask a partner for a child, adopt or foster to take a child in "
    "as the hero's own or into their care, name to name the hero's newborn child (aimed at the child; kin_name: the "
    "name as said), hire_carer or end_carer to hire or let go a carer for the home's children (aimed at the carer; "
    "aimed at a child, an unnamed hand), apprentice to apprentice a youth (aimed at them; second_target_id: the "
    "master), blood_price to pay someone who seeks redress for a killing, talk_round to talk a spouse out of ending "
    "the marriage, bring_home to bring a child taken in by others back home, child_home or child_away to choose, "
    "when parting from a partner who is expecting, that the child live with the hero or with the partner), "
    "and finance "
    "(borrow, repay or lend, for lend), holding (rent_room, rent_house, buy_house, buy_stall, buy_workshop, stock, "
    "margin, draw, sell_room, sell_house, sell_stall or sell_workshop (the holding it names; sell when it names none), "
    "store, fetch, stake or cash_stake, for own), money (the amount of coin as the line words it, number "
    "and coin; also an offering's, for rite, a gift's or a loan's toward a trouble, for undertaking, and what is put "
    "into a building, for build), unpaid (true: the hero says "
    "they work or give goods for nothing, for build; quantity there is the hours worked or the number given), "
    "place_name and place_words (what the line calls a building it has built, and how it describes it, in the line's "
    "own words, for build), build_rooms (the rooms the line wants in a building it orders, of stable, guest room, "
    "forge, workbench and work table, for build), and manner "
    "(for talk only: how the hero says it, one of polite, rude, flattering, flirting, joking, honest, blunt, generous, "
    "pushy, threatening or plain; leave it out when nothing stands out), and given_name (for talk or a claim: the name the hero gives as their own in "
    "this line, word for word, whether or not it is true: \"Call me Tam\" gives Tam; never a name asked after or "
    "spoken of), and claim (for check with deceive only: belong when the hero says they belong, work or are expected in "
    "a place here or a road away, with that place among the topics when the line names it; sent_by when they say "
    "somebody sent them, with claim_name, who, word for word, and the topics or step they ask for; not_me when they "
    "say that a deed they are blamed for wasn't theirs). A check to "
    "persuade, intimidate or deceive a person is aimed at them, with the topics or step it is about when the line "
    "says (\"I lean on him about the body\"). Paying what a person here asks (an ask in SCENE: \"I pay him\", \"here's "
    "your silver\") is pay, aimed at that ask; buying their wares is buy. When the line is "
    "unclear and no reading fits, "
    "question is the one short question to ask the player, and question_about the family it is about; it asks only "
    "what the line leaves open (which of SCENE is meant, or what the hero means to do) and never supposes that "
    "anything not in SCENE is here (no \"the broth he slid over\"). HERO, when given, is what the hero already holds "
    "though SCENE may not list it, never supposed: the passage they hold on a line (going on with it, rejoining it or "
    "giving it up is move with trip, aimed at nothing, even with the coach or ship out of sight; stopped is true "
    "when it waits to be rejoined), their rides and where each stands (parking one, taking it back, having it mended "
    "is ride with ride_act), their close kin by id and tie (a spouse or partner a kin line is asked of), and plans: "
    "what the hero knows people here have in hand, and whether the hero is in it (\"it\", \"this\", \"the job\", \"us\", "
    "being in or out, said of a plan, is said of these). A "
    "proposal of marriage (\"will you marry me?\") is never talk: it is party aimed at them, with romance ask, or "
    "kin wed when HERO names them the hero's partner. Idioms and figures of speech mean what they mean "
    "(\"give it a rest\" is no rest; \"break a leg\" is no attack). Give no reading for what none of FAMILIES does (a "
    "song, a gesture, a thought). A refusal or a declined offer (\"no thanks\", \"not now\", \"forget it\") is talk, "
    "with the one who offered or is being talked with; so is a remark said aloud (\"I hate this weather\"). "
    "A question about what is to be had here (\"what is there to eat?\", \"what do we have to drink?\") while "
    "someone here is being talked with is talk, asked of them, not status: status is the hero asking about their "
    "own health, level, pack, quests or skills (\"what am I carrying?\"). A person's topics are only those the line "
    "plainly asks of: their wares when it asks what they sell or what something costs, not whatever they happen "
    "to have. While someone here is being talked with, a line said to them (\"you\", their name) that asks for, "
    "asks after or acts on something not in SCENE (a dish or drink they spoke of, a thing they mentioned: \"can I "
    "have that broth you offered?\", \"I eat the stew you set out\") is talk with them, asked of them: they answer "
    "whether it can be had. It is no question back to the player, and no free action. "
    "Words in quotation marks are the hero speaking them: the line is talk, to the person they name or address, "
    "else the one being talked with, whatever small action goes with them ('\"Rough night?\" I slide onto a stool' "
    "is talk), unless that action is itself another of FAMILIES ('\"Stand back!\" I swing at the guard' is an "
    "attack); a question in quotation marks is asked of that person, never recalled as lore; its topics and step are "
    "read from the quoted words. "
    + WORLD_DATA_RULE + "\nPLAYER: {v0}\nCONTEXT: ",
)
# The same prompt where someone here has a plan the hero may have a hand in, with whether a line only wonders about that.
# Said in every scene, it turned questions about other things ("would some rope be worth it?") away from the person they
# were put to; said among FAMILIES' meanings, the model mostly left it out (2026-12-23).
_SLOTS_KEY, _SLOTS_RULE = "\"asks\": false, \"slots\"", "slots hold only what the line says: "
_PLANS_PROMPT = prompt_template(
    "rpg.turn_intent.readings_with_plans", "3",
    _PROMPT.text.replace(_SLOTS_KEY, "\"asks\": false, \"wonders\": false, \"slots\"").replace(
        _SLOTS_RULE,
        "wonders is only for a reading of the undertaking family, and left out of every other: true when the line puts it to "
        "nobody, the hero only weighing or supposing it, or how someone would take it, speaking of the people in it and to "
        "none of them (\"should I offer them a hand?\", \"would she stop if I talked to her?\"); never for what is put to "
        "someone here, however it is worded (\"mind if I lend a hand?\", \"Dace, what if I warned them for you?\"). "
        + _SLOTS_RULE))


@dataclass(frozen=True)
class ModelReading:
    """What the intent call made of the line: the reading to plan, the two to ask between, or the question to ask."""

    reading: IntentCandidate | None = None
    between: tuple[IntentCandidate, IntentCandidate] | None = None
    question: str = ""
    question_about: str = ""  # the family the question is about (whom to attack, where to go), for its answers
    unavailable: bool = False  # no model, or none in time: only the cards run (RQ-8.8)


SCENE_MOST = 80


def _in_prompt(scene: SceneView) -> list[Any]:
    """The entities the model is shown: past ``SCENE_MOST``, first what is sold elsewhere is left out, then the things
    that aren't here (a rich world lists some 70 offers, and they cut off the hero's quests, skills and abilities, so
    a power named in a typed line was never read)."""
    left_out = [({"offer": 2, "item": 1}.get(entity.kind, 0) if not entity.here else 0, index)
                for index, entity in enumerate(scene.entities)]
    return [scene.entities[index] for index in sorted(index for _, index in sorted(left_out)[:SCENE_MOST])]


def _scene_rows(scene: SceneView) -> list[dict[str, Any]]:
    # A person's other names (what they do, what they are called) let the model read "the union leader" or "the
    # bartender" as the one meant; one present also says what a line may ask them about and the steps it may answer.
    rows = []
    for entity in _in_prompt(scene):
        row: dict[str, Any] = {"id": entity.entity_id, "kind": entity.kind,
                               "name": entity.names[0] if entity.names else entity.entity_id}
        if entity.kind == "person" and len(entity.names) > 1:
            row["also"] = list(entity.names[1:6])
        if entity.here:
            row["here"] = "yes"
        if entity.topics:
            row["topics"] = [{"id": topic, "about": about} for topic, about in entity.topics[:24]]
        if entity.steps:
            row["steps"] = [{"step": address, "asks": asks} for address, asks in entity.steps[:8]]
        if entity.working:
            row["working"] = entity.working
        if entity.weaknesses:
            row["weaknesses"] = [{"weakness": tag, "names": names} for tag, names in entity.weaknesses[:4]]
        rows.append(row)
    return rows


def _hero_rows(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """What the hero already holds that SCENE lists only when it is here (intent prompt v29, from the owed intent
    gates of 2026-12-17): the passage they hold on a line, their rides and where each stands, their close kin by tie,
    and the powers of those who travel with them, with the order that asks for each (powers.md, 8). Without it "I rejoin the coach" names nothing the reader may suppose, and "keep our home" no one's spouse."""
    from app.apps.rpg.rules.family.kin import kin_of
    from app.apps.rpg.rules.lines import line_of
    from app.apps.rpg.rules.passage import trip_of
    from app.apps.rpg.rules.rides import definition_of, place_of, ride_id_of, ride_rows

    places = _d(_d(_sections.world_model_of(simulation)).get("locations"))
    out: dict[str, Any] = {}
    trip = trip_of(simulation)
    if trip:
        line = line_of(simulation, _s(trip.get("line_id")))
        to = _s(trip.get("to"))
        out["passage"] = {"line": _s(line.get("name")) or _s(trip.get("line_id")),
                          "to": _s(_d(places.get(to)).get("name")) or to,
                          "stopped": _s(trip.get("status")) == "interrupted"}
    rides = []
    for row in ride_rows(simulation):
        where, place = place_of(row)
        ride = {"name": _s(row.get("name")) or _s(definition_of(simulation, ride_id_of(row)).get("name")),
                "where": "with the hero" if where == "with_party" else f"{where} at "
                         + (_s(_d(places.get(place)).get("name")) or place)}
        if row.get("broken") is True:
            ride["broken"] = True
        rides.append(ride)
    if rides:
        out["rides"] = rides[:6]
    kin = [{"id": person, "tie": _s(row.get("word"))} for person, row in sorted(kin_of(simulation, "hero").items())
           if row.get("close")]
    if kin:
        out["kin"] = kin[:12]
    from app.apps.rpg.rules.party.member_powers import held
    from app.apps.rpg.rules.party.members import active_members
    from app.apps.rpg.rules.party.orders import POWER

    theirs = [{"who": _s(row.get("npc_id")), "power": _s(power.get("name")), "order": f"{POWER}{_s(power.get('ability_id'))}"}
              for row in active_members(simulation) for power in held(simulation, _s(row.get("npc_id")))]
    if theirs:
        out["companions_powers"] = theirs[:12]
    return out


def _level_choices(simulation: Mapping[str, Any], document: Mapping[str, Any]) -> list[str]:
    """What the hero's growth offers a reading to name (ability-trees.md): with points waiting, each skill's next
    rank, each ability not yet known and each attribute (the rule says what one still needs); and the services
    someone here could do (an augment installed or removed, a respec, a power taught)."""
    from app.apps.rpg.rules.player import tree as growth_tree
    from app.apps.rpg.rules.player.progression import ATTRIBUTES
    from app.apps.rpg.rules.player.services import service_choices

    from app.apps.rpg.rules.party.paths import choices as member_choices
    from app.apps.rpg.rules.powers import learning

    player = _d(_sections.player_state_of(simulation))
    state = _d(document.get("state"))
    tree = _d(state.get("ability_tree"))
    members = member_choices(simulation, tree)  # a member's waiting pick (party.md, 5)
    if not growth_tree.is_growth_tree(tree):
        return members
    offered: list[str] = []
    if int(player.get("unspent_points") or 0) > 0:
        known = {_s(item) for item in _l(_d(state.get("ability_state")).get("unlocked"))}
        offered += [f"skill:{skill_id}" for skill_id in sorted(_d(player.get("skills")))]
        offered += [f"ability:{ability_id}" for ability_id in growth_tree.abilities(tree) if ability_id not in known]
        offered += [f"attribute:{name}" for name in ATTRIBUTES]
    return [*offered, *service_choices(document), *learning.choices(simulation), *members]


def _parse(raw: str) -> tuple[list[dict[str, Any]], str, str]:
    match = re.search(r"\{.*\}", _s(raw), flags=re.DOTALL)
    try:
        payload = json.loads(match.group(0)) if match else {}
    except json.JSONDecodeError:
        return [], "", ""
    payload = _d(payload)
    about = _s(payload.get("question_about"))
    return ([_d(row) for row in _l(payload.get("readings"))][:3], _s(payload.get("question")).strip()[:200],
            about if about in FAMILIES else "")


def _slots(raw: Mapping[str, Any], *, target: str, scene: SceneView, choices: list[str] | None) -> ReadingSlots:
    """The slots a reading names that the scene and the rules can take; each other one is dropped."""
    from app.apps.rpg.rules.party.orders import ORDERS, POWER

    kept: dict[str, Any] = {}
    raw = {**raw, **({"status": [topic for topic in _l(raw.get("status")) if topic in STATUS_TOPICS]}
                     if "status" in raw else {})}
    for key, value in raw.items():
        try:
            ReadingSlots(**{key: value})
        except (ValidationError, TypeError):
            continue
        kept[key] = value
    if kept.get("order") and kept["order"] not in ORDERS and not kept["order"].startswith(POWER):
        kept.pop("order")
    if kept.get("status"):
        kept["status"] = tuple(topic for topic in kept["status"] if topic in STATUS_TOPICS)
    if kept.get("choice") and choices is not None and kept["choice"] not in choices:
        kept.pop("choice")  # the growth rule refuses what it does not offer
    person = next((entity for entity in scene.entities if entity.entity_id == target and entity.kind == "person"), None)
    asked_of = scene.entity(scene.focus_id) if person is None and scene.focus_id else person
    if kept.get("topics"):
        # Of what the person may be asked (never a secret), or anything the world names that anyone may know of.
        theirs = {topic for topic, _ in (asked_of.topics if asked_of else ())}
        known = {entity.entity_id for entity in scene.entities if entity.kind in {"place", "group", "person", "item"}}
        kept["topics"] = tuple(topic for topic in dict.fromkeys(kept["topics"]) if topic in theirs | known)
    if kept.get("step") and kept["step"] not in {address for address, _ in (asked_of.steps if asked_of else ())}:
        kept.pop("step")
    foe = scene.entity(target) if target else None
    if kept.get("weakness") and kept["weakness"] not in {tag for tag, _ in (foe.weaknesses if foe else ())}:
        kept.pop("weakness")  # one the target has, by the scene
    return ReadingSlots(**{key: value for key, value in kept.items() if value not in (None, "", ())})


def valid_readings(rows: list[dict[str, Any]], scene: SceneView, *,
                   choices: list[str] | None = None) -> list[IntentCandidate]:
    """The readings the planner can carry out, best first: a family it runs, aimed at a thing really in the scene of a
    kind that family takes, with the slots the rules can take."""
    kinds = {entity.entity_id: entity.kind for entity in scene.entities}
    here = {entity.entity_id for entity in scene.entities if entity.here}
    kept: list[IntentCandidate] = []
    for row in rows:
        family, target = _s(row.get("family")), _s(row.get("target_id"))
        if family not in FAMILIES and _s(_d(row.get("slots")).get("fight_move")):
            family = "attack"  # a way to spend the turn, named by its slot ("fight_move") and not its family
        if family not in FAMILIES:
            continue
        kind = kinds.get(target, "") if target else ""
        if target and FAMILIES[family][1] == {""}:  # a family aimed at nothing ("how do I stand on this quest?"): its
            target, kind = "", ""  # target is dropped, not the reading
        own_home = family == "party" and not target and _s(_d(row.get("slots")).get("kin")) == "home"
        # The passage the hero holds is gone on with, rejoined or given up aimed at nothing (travel-modes.md, 10; the
        # planner carries it): until the owed intent gate of 2026-12-17 every such typed line was dropped here.
        held_trip = family == "move" and not target and _s(_d(row.get("slots")).get("trip")) in {"go_on", "rejoin",
                                                                                                 "give_up"}
        loading = family == "attack" and _s(_d(row.get("slots")).get("fight_move")) == "reload"
        if loading:
            target, kind = "", ""
        if (target and target not in kinds or kind not in FAMILIES[family][1]) and not (own_home or held_trip):
            continue  # (a home of the hero's own is the one party reading aimed at no one: family.md, 7)
        reason = "model_reading"
        if family == "check":
            check = _s(row.get("check"))
            if check not in CHECK_KINDS:
                continue
            reason = f"check:{check}"
        elif family == "move" and _s(row.get("check")) == "sneak":  # going in unseen (crime-and-law.md, 6)
            reason = "check:sneak"
        second = _s(row.get("second_target_id"))
        allowed = ({"person", "creature"} if family in {"ability", "order", "use_item"} else
                   {"item"} if family == "build" else {"person"})  # what is given to a building work is a thing
        # What an ability opens (powers.md, 6), the hero's or a companion's, is a door a road away, or a strongbox: the
        # rule says whether it is in reach.
        opened = (family in {"ability", "order"}) and kinds.get(second) in {"place", "strongbox", "ward"}
        # What a working is for (powers.md, 10): one that seeks, someone or something that need not be here (the rule
        # says whether the hero knows of them); one that mends, a ride of the hero's own.
        working = getattr(scene.entity(target), "working", "") if family == "ability" else ""
        worked = (working == "seek" and kinds.get(second) in {"person", "item"}
                  or working == "mend" and kinds.get(second) == "item" and second in here)
        if second and not opened and not worked and (kinds.get(second) not in allowed or second not in here):
            second = ""  # a receiver, seller or buyer is someone here; an ability's or an order's, the foe it names
        try:
            confidence = max(0.0, min(1.0, float(row.get("confidence") or 0)))
        except (TypeError, ValueError):
            confidence = 0.0
        slots = _slots(_d(row.get("slots")), target=target, scene=scene,
                       choices=list(choices) if choices is not None else None)
        if slots.claim and family == "talk" and kind == "person" and row.get("asks") is not True:
            family, reason = "check", "check:deceive"  # a claim is tested (stealth-and-intrigue.md, 6)
        elif slots.claim and reason != "check:deceive":
            slots = slots.model_copy(update={"claim": "", "claim_name": ""})
        wonders = family == "undertaking" and row.get("wonders") is True
        kept.append(IntentCandidate(family=family, target_id=target or None, target_kind=kind or None,  # type: ignore[arg-type]
                                    confidence=confidence, reason=reason, second_target_id=second or None,
                                    slots=slots, asks=row.get("asks") is True or wonders, wonders=wonders))
    return sorted(kept, key=lambda reading: -reading.confidence)


def answered(asked: list[IntentCandidate], scene: SceneView, *, choices: list[str] | None = None) -> IntentCandidate | None:
    """A line that asks or supposes, none of whose readings may be done ("what if I attacked the guide?", "who is the
    Archon?"): a question to whoever here can answer it, the one it names, the one being talked with, or the only
    person here. Its readings together say how sure the reading is that it asks; their targets and topics are what it
    asks about."""
    here = [entity.entity_id for entity in scene.of("person", here=True)]
    named = [reading.target_id for reading in asked if reading.target_id in here]
    answerer = next(iter(named), "") or (scene.focus_id if scene.focus_id in here else "") or (
        here[0] if len(here) == 1 else "")
    confidence = min(1.0, sum(reading.confidence for reading in asked))
    if not answerer or confidence < TRUSTED:
        return None
    about = [topic for reading in asked for topic in (*reading.slots.topics, reading.target_id or "")
             if topic and topic != answerer]
    return IntentCandidate(family="talk", target_id=answerer, target_kind="person", confidence=confidence,
                           reason="model_reading", asks=True,
                           slots=_slots({"topics": about} if about else {}, target=answerer, scene=scene,
                                        choices=choices))


def decide(readings: list[IntentCandidate]) -> ModelReading:
    """The reading to plan; two close, different readings to ask between; or nothing (a free action)."""
    trusted = [reading for reading in readings if reading.confidence >= TRUSTED]
    if not trusted:
        return ModelReading()
    first = trusted[0]
    second = next((reading for reading in trusted[1:]
                   if (reading.family, reading.target_id) != (first.family, first.target_id)), None)
    if second is not None and {first.family, second.family} == {"equip", "unequip"}:
        # "I put the bow away and take up the pistol" is one act: what is taken up takes the other's place.
        return ModelReading(reading=first if first.family == "equip" else second)
    if second is not None and first.confidence - second.confidence < CLOSE:
        return ModelReading(between=(first, second))
    return ModelReading(reading=first)


@model_call("intent")
def read_with_model(document: Mapping[str, Any], scene: SceneView, text: str) -> ModelReading:
    """The intent call's reading of ``text`` in ``scene``; no reading without a model, or past its time."""
    from app.apps.rpg.foundation.llm_app_gateway import build_app_llm_gateway
    from app.apps.rpg.rules.party.orders import ORDERS

    gateway = build_app_llm_gateway()
    if gateway is None:
        return ModelReading(unavailable=True)
    simulation = _d(_sections.simulation_state_of(document))
    choices = _level_choices(simulation, document)
    held = _hero_rows(simulation)
    template = _PROMPT
    if any(entity.kind == "undertaking" for entity in scene.entities):  # what its choices speak of (undertakings.md, 9)
        from app.apps.rpg.rules.undertakings.card import in_hand

        template = _PLANS_PROMPT
        held.update({"plans": plans} if (plans := in_hand(simulation)) else {})
    context = {"FAMILIES": {family: meaning for family, (meaning, _) in FAMILIES.items()}, "SCENE": _scene_rows(scene),
               "STATUS_TOPICS": list(STATUS_TOPICS), "ORDERS": dict(ORDERS),
               **({"LEVEL_CHOICES": choices} if choices else {}), **({"HERO": held} if held else {}),
               **({"talking_with": scene.focus_id} if scene.focus_id else {}),
               "location": _s(_d(_sections.player_state_of(simulation)).get("location_id"))}
    prompt = world_prompt(template, context, names={"v0": "player_input"}, v0=text[:500])
    try:
        raw = gateway.generate(prompt, timeout_s=INTENT_TIMEOUT_SECONDS,
                               provider_options={"temperature": 0.0, "max_tokens": 400,
                                                 "chat_template_kwargs": {"enable_thinking": False}})
    except Exception:
        logger.warning("rpg_turn_intent_failed", exc_info=True)
        return ModelReading(unavailable=True)
    rows, question, about = _parse(_s(raw))
    readings = valid_readings(rows, scene, choices=choices)
    if readings or question:
        attach_outcome("accepted")
    else:
        attach_outcome("refused" if rows else "malformed", "no reading the scene holds" if rows else "no reading")
    # Asked or supposed, not done: an answer, the hero's standing, or a look at something here; a question about a
    # place elsewhere ("what is the pass like?") is no look at it, and no deed is done.
    # Asked of someone not here, the line is a question to someone who is (``answered``).
    here = {entity.entity_id for entity in scene.entities if entity.here}
    # The line asks when its best reading does: a lower one that would do the deed is not done either.
    line_asks = bool(readings) and readings[0].asks
    asked = [reading for reading in readings if reading.asks or line_asks]
    # Asking somebody to be let in on what they are up to, or about it, is done by asking (and is no talk besides),
    # not by wondering about it.
    asking = bool(readings) and not readings[0].wonders and is_asking(readings[0].target_id or "")

    def stands(reading: IntentCandidate) -> bool:
        if asking and (reading.family == "talk" or is_asking(reading.target_id or "")):
            return reading.family != "talk" and not reading.wonders
        return not (reading.asks or line_asks) or reading.family in _ASKING and (
            reading.family == "status" or not reading.target_id or reading.target_id in here)

    readings = [reading for reading in readings if stands(reading)]
    decided = decide(readings)
    if decided.reading is None and decided.between is None:
        answer = answered(asked, scene, choices=choices) if asked else None
        if answer is not None:
            return ModelReading(reading=answer)
    if decided.reading is None and decided.between is None and question:
        return ModelReading(question=question, question_about=about)
    return decided


__all__ = ["CLOSE", "FAMILIES", "TRUSTED", "ModelReading", "answered", "decide", "read_with_model", "valid_readings"]
