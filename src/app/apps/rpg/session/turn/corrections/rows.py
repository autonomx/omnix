"""Corrections of the rows the model wrote, before any of them is held to be a reading."""
from __future__ import annotations

import re
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.reads import hero_location
from app.apps.rpg.rules.ability_use import named_by_itself
from app.apps.rpg.rules.economy.staples import is_stall
from app.apps.rpg.rules.economy.wares import sellers_here, stall_named
from app.apps.rpg.rules.intent.reading import IntentCandidate
from app.apps.rpg.rules.occupation import role_of
from app.apps.rpg.rules.powers import wards
from app.apps.rpg.rules.quest.progress import shown_here
from app.apps.rpg.rules.wayside import encounter_of, strangers_here
from app.apps.rpg.session.turn.intent_decide import CLOSE
from app.apps.rpg.session.turn.intent_line import Line, ModelReading, correction, settled, told
from app.apps.rpg.session.turn.intent_prompt import TRUSTED
from app.apps.rpg.session.turn.intent_quests import offered_by_them
from app.apps.rpg.session.turn.intent_rows import _with_ids
from app.apps.rpg.session.turn.naming import bought_by_name, named_here, named_in, words_of as _words


@correction("I talk to the Moth")
def ability_not_talk(line: Line) -> list[dict[str, Any]] | None:
    """An ability of the hero's own, named by itself, was said to the archivist standing by."""
    used = {entity.entity_id for entity in line.scene.entities if entity.kind == "ability"
            and any(_words(name) == _words(line.text).removeprefix("i ") for name in entity.names)}
    if len(used) != 1 or not line.rows or _s(line.rows[0].get("family")) != "talk":
        return None
    return [{"family": "ability", "target_id": used.pop(), "confidence": TRUSTED + CLOSE}]


@correction("I use Iron Grip")
def perk_by_name(line: Line) -> ModelReading | None:
    """A perk works of itself, and is no act: named as one, the rule says so."""
    if not line.rows or _s(line.rows[0].get("family")) != "ability":
        return None
    own = named_by_itself(line.document, line.text)
    return settled("ability", own, "ability", confidence=TRUSTED + CLOSE) if own else None


@correction("I slip along behind the reserve cart, unseen")
def sneaks_by_no_one(line: Line) -> list[dict[str, Any]] | None:
    """Following unseen was aimed at a thing, a cart, and so at nothing that can be followed: it was not understood. It is
    the hero sneaking. So is a move made unseen to nowhere the map knows ("I creep past the guards into the vault
    rooms"), which was refused as a place not known."""
    best = line.rows[0] if line.rows else {}
    aimed = line.scene.entity(_s(best.get("target_id")))
    past = _s(best.get("family")) == "move" and _s(best.get("check")) == "sneak" and not _s(best.get("target_id"))
    behind = _s(best.get("family")) == "stealth" and aimed is not None and aimed.kind not in {"stealth", "person"}
    if not past and not behind:
        return None
    return [{"family": "check", "check": "sneak", "confidence": best.get("confidence"), "asks": best.get("asks") is True, "slots": {}}]


_WARES = re.compile(r"\b(?:wares|goods|merchandise|for sale|on offer|sells?|selling)\b", re.I)
_SHOPS_FOR = re.compile(r"\b(?:look|looking|search|searching|shop|shopping|hunt|hunting)\s+(?:\w+\s+)?for\b"
                        r"[^.;,]*\b(?:to (?:buy|hire|rent)|for sale|(?:at|in|on|among|through|around) the (?:[\w'-]+ ){0,3}"
                        r"(?:stalls?|market|shops?|stores?))\W*$", re.I)

_LOOKS_OVER = re.compile(r"^\W*(?:i|we)\s+(?:\w+\s+){0,2}?(?:look(?! for)|browse|see|view|examine|inspect|study|survey)\b[^.;,]*"
                         r"\b(?:wares|goods|merchandise)\W*$", re.I)
_NOT_ON_SALE = re.compile(r"\b(?:steal\w*|stole|stolen|lost|missing|ruined|spoil(?:ed|t)|burn(?:ed|t)|seized|hidden|tak(?:e|es|en|ing)|took)\b", re.I)


_LOOKS_FOR = re.compile(r"^\W*(?:i|we)\s+(?:\w+\s+){0,2}?(?:look|search|hunt)\w*\s+(?:\w+\s+)?for\b", re.I)


@correction("I look for the sealed cart in the yard")
def looks_for_the_quests_thing(line: Line) -> list[dict[str, Any]] | None:
    """What a quest asks for here, looked for by its name, was an unsure look at the tools on sale, for it is nothing
    of the scene: the whole tool stall was read out. It is a search for that quest."""
    best = line.rows[0] if line.rows else {}
    aimed = line.scene.entity(_s(best.get("target_id")))
    if _s(best.get("family")) != "look" or best.get("asks") is True or aimed is None or aimed.kind != "offer" \
            or not _LOOKS_FOR.match(line.text) or _WARES.search(line.text) or _SHOPS_FOR.search(line.text):
        return None
    said = {word for word in _words(line.text).split() if len(word) > 3}
    if said & {*_words(" ".join(aimed.names)).split()}:
        return None
    asked = {quest.entity_id: len(said & {*_words(quest.now).split()})
             for quest in line.scene.of("quest", here=True) if "search" in quest.checks}
    best_asked = [quest for quest, words in asked.items() if words and words == max(asked.values())]
    if len(best_asked) != 1:
        return None
    return [{**best, "family": "check", "check": "search", "target_id": best_asked[0], "slots": {},
             "confidence": TRUSTED + CLOSE}]


@correction("I look over Yeva Brack's wares")
def looks_over_wares(line: Line) -> ModelReading | None:
    """A look at what somebody sells was aimed at the first thing they sell, which nobody looks at, and was asked back
    with a list of the people here. It is told as their wares, as their own card is; nothing is bought. So is one at
    what a stall here sells, which is nobody of the scene. Somebody who looks for a thing to buy has not chosen one:
    "I look for a horse to buy" paid four gold for the first horse, and one looked for "at the medicine stall" was
    paid for. Whose wares they are is as the line names them: at Iven's, the day-old bread of the one beside him was
    shown, and then nothing at all."""
    best = line.rows[0] if line.rows else {}
    if _s(best.get("family")) in {"look", "buy"} and _LOOKS_OVER.match(line.text) and not _NOT_ON_SALE.search(line.text):
        said = f" {_words(line.text)} "
        named = [entity.entity_id for entity in line.scene.of("person", here=True) if named_in(entity, said)]
        stall = _s(stall_named(line.simulation, line.text).get("provider_id"))  # the provisions stall's: the fine goods' was
        if stall or len(named) == 1:
            return _wares_of(stall or named[0])
    aim = _s(best.get("target_id"))
    shops = _s(best.get("family")) == "buy" and _SHOPS_FOR.search(line.text)
    if _s(best.get("family")) != "look" and not shops or not aim:
        return None
    on_sale = _d(_d(_sections.world_model_of(line.simulation)).get("offers"))
    seller = next((_s(who) for who, offers in on_sale.items() if aim == who and _WARES.search(line.text)
                   or any(_s(_d(offer).get("offer_id")) == aim for offer in _l(offers))), "")
    if not seller or seller not in line.here and seller not in {
            _s(row.get("provider_id")) for row in sellers_here(line.simulation)}:
        return None
    return _wares_of(seller)


def _wares_of(seller: str) -> ModelReading:
    return ModelReading(reading=IntentCandidate(family="buy", second_target_id=seller, confidence=TRUSTED + CLOSE,
                                                reason="model_reading"))


_SELLS_FOOD = re.compile(r"\b(?:bak(?:er|ess)|(?:green|fish|cheese|pie)?-?(?:monger|grocer)|victualler|costermonger"
                         r"|(?:bread|food|pie|cake|bun|fish|fruit|soup|broth|meat|egg|cheese|noodle|provisions?)[- ]?"
                         r"(?:seller|vendor|hawker|trader|stall[- ]?(?:keeper|holder)))\b", re.I)
_BUYS_OR_ASKS = re.compile(r"^\W*(?:i|we)(?: will|['\u2019]ll|(?: would|['\u2019]d) like to)? (?:buy|order|purchase)\b"
                           r"|\bwhat\b[^.;]*\b(?:sells?|selling|for sale|on offer)\b|\bwares\b", re.I)


@correction("I buy ten loaves of bread from Ada Harker")
def serves_at_the_stall(line: Line) -> ModelReading | None:
    """Somebody the story made a seller of food has no wares of their own: asked for bread, the bread-seller had none,
    at a stall she stood selling it from. What they sell is the settlement's provisions stall's, told with its prices."""
    if not _BUYS_OR_ASKS.search(line.text) or bought_by_name(line.scene, line.text)[0]:
        return None
    said = f" {_words(line.text)} "
    named = named_here(line.scene, line.text) or [  # in full first: her son Sim Harker stood beside her
        entity.entity_id for entity in line.scene.of("person", here=True) if named_in(entity, said)]
    if len(named) != 1 or not _SELLS_FOOD.search(role_of(line.simulation, named[0])):
        return None
    if _l(_d(_d(_sections.world_model_of(line.simulation)).get("offers")).get(named[0])):
        return None
    stall = next((who for row in sellers_here(line.simulation) if is_stall(who := _s(row.get("provider_id")))), "")
    return _wares_of(stall) if stall else None


_TURN_BACK = re.compile(r"^\W*(?:please\s+)?(?:(?:undo|rewind)(?:\W+(?:that|this|it|please))*\W*$"
                        r"|(?:undo|rewind|take back|go back)\b.*\b(?:turns?|moves?)\W*$"
                        r"|(?:re)?load\b.*\bsave(?: point)?\W*$)", re.I)


@correction("rewind one turn")
def takes_a_turn_back(line: Line) -> ModelReading | None:
    """A turn taken back is the game's own button: the line was answered as a wish put to the storyteller."""
    return told("undo") if _TURN_BACK.match(line.text) else None


_DO_NEXT = re.compile(r"\W*(?:so,? |well,? )?what (?:do|should|can|must) (?:i|we) do (?:next|now)(?: then)?\W*"
                      r"|\W*(?:what now|what(?:'|\u2019)?s next(?: for me)?|where do i go (?:next|from here))\W*", re.I)


@correction("What do I do next?")
def whats_next(line: Line) -> ModelReading | None:
    """Said to no one, it asks the quest log: whoever was last spoken to answered it with a shrug."""
    return told("quests") if not line.called and _DO_NEXT.fullmatch(line.text) else None


_SETTINGS = re.compile(r"\b(?:game|campaign|difficulty|play|the|my|what) settings\b"
                       r"|\b(?:set|change|lower|raise|make|turn|put)\b[^.;\"]*\b(?:the|my|game|check) difficulty\b"
                       r"|\bmake (?:the )?(?:game|fights|combat|checks) (?:easier|harder)\b", re.I)


@correction("Set the difficulty to hard")
def settings_meant(line: Line) -> ModelReading | None:
    """The rules of play are the game's own screen: the line was answered as a wish put to the storyteller."""
    return told("settings") if not line.called and _SETTINGS.search(line.text) else None


_LOOKS_ABOUT = re.compile(r"^\W*(?:i\s+)?(?:(?:take|have) a (?:good |long |quick )?)?look (?:around|about)(?: (?:here|me|us|the place|again|carefully))*\W*$", re.I)


@correction("look around")
def looks_about(line: Line) -> list[dict[str, Any]] | None:
    """A look around, with nothing named, was aimed at a place next door ("You are at Lamplit Rest, not there")."""
    best = line.rows[0] if line.rows else {}
    if not _LOOKS_ABOUT.match(line.text) or _s(best.get("family")) != "look" or not _s(best.get("target_id")):
        return None
    return [{**best, "target_id": "", "confidence": max(TRUSTED + CLOSE, float(best.get("confidence") or 0))}]


_WANTED_BOARD = re.compile(r"\b(?:wanted|bount(?:y|ies))\b[^.;?]*\b(?:board|posters?|notices?|lists?|sheets?|bills?)\b", re.I)
_LOOKED_AT = frozenset({"look", "inspect", "check", "use_item", "job_board", "work"})


@correction("I read the wanted board at the watch post")
def reads_the_wanted_board(line: Line) -> list[dict[str, Any]] | None:
    """The board at the law's post was looked at as a thing of the place, and there was nothing like that to look at."""
    best = line.rows[0] if line.rows else {}
    if (_s(best.get("family")) not in _LOOKED_AT or best.get("asks") is True or not _WANTED_BOARD.search(line.text)
            or line.scene.entity("law:board") is None):
        return None
    return [{"family": "law", "target_id": "law:board", "confidence": TRUSTED + CLOSE}]


_THE_CELLS_LOCK = re.compile(r"\b(?:pick|force|work|jimmy|crack)\b[^.;?]*\block\b", re.I)
_ANOTHERS_LOCK = re.compile(r"\b(?:strong-?box|chest|till|coffer|safe|cabinet|drawer)\b", re.I)


@correction("I pick the lock")
def works_the_cells_lock(line: Line) -> list[dict[str, Any]] | None:
    """In the cells the lock is the cell's: aimed at the town's strongbox, the try was refused as no act for the cells."""
    best = line.rows[0] if line.rows else {}
    if (not best or best.get("family") == "law" or best.get("asks") is True or not _THE_CELLS_LOCK.search(line.text)
            or _ANOTHERS_LOCK.search(line.text) or line.scene.entity("law:pick_lock") is None):
        return None
    return [{"family": "law", "target_id": "law:pick_lock", "confidence": TRUSTED + CLOSE}]


_THEM = frozenset({"him", "her", "his", "them", "their", "they", "he", "she", "you"})


@correction("I read the tally board")
def looks_at_what_stands_here(line: Line) -> list[dict[str, Any]] | None:
    """A look at something the place's own description names, a board or a well, or that a quest showed here, a waybill
    on a cart, which is no thing of the scene and has no id to aim at, was refused ("There is nothing like that here to
    look at"), or aimed at somebody the line doesn't speak of. It is the look around that tells it."""
    best = line.rows[0] if line.rows else {}
    if _s(best.get("family")) not in {"look", "inspect"} or best.get("asks") is True:
        return None
    aim, said = _s(best.get("target_id")), _words(line.text).split()
    aimed = line.scene.entity(aim)
    unspoken = aimed is not None and aimed.kind == "person" and not _THEM & {*said} and not any(
        word in said for name in (*aimed.names, role_of(line.simulation, aim)) for word in _words(name).split())
    if not aim or aimed is not None and not unspoken:
        return None
    place = _d(_d(_d(_sections.world_model_of(line.simulation)).get("locations")).get(hero_location(line.simulation)))
    stands = set(_words(" ".join([_s(place.get("description")), *shown_here(line.simulation)])).split())
    if not any(len(word) > 3 and word in stands for word in said):
        return None
    return [{**best, "family": "look", "target_id": ""}, *line.rows[1:]]


_READS = re.compile(r"\b(?:read|study|examine|inspect|compare|check|look (?:at|over|through|in|into)|open)\b"
                    r"|\b(?:lay|hold|put|set|match)\b.*\b(?:against|beside|alongside|next to)\b", re.I)
_OTHERS_READ = re.compile(r"\b(?:where|so|so that|for)\b(?![^,.;]*\b(?:i|we)\b)[^,.;]*\bread\b", re.I)  # "where the whole row can read it"
_OF_A_THING = frozenset({"use_item", "settle", "drop", "manipulate"})


@correction("I compare the waybill's count with the copy-book")
def reads_what_they_hold(line: Line) -> list[dict[str, Any]] | None:
    """Reading a thing carried for a quest, a ledger or a letter, was using it ("not something you can use like that"),
    putting it down ("I lay the copy-book against the shift board"), closing the quest itself, or a search of the place
    ("Nothing stands out", with the answer in the hero's hands). It is a look at the thing, which tells what is in it.
    So is a look the reader was too unsure of to say at what ("I hold the vial's cork against the chits")."""
    best = line.rows[0] if line.rows else {}
    aimed = line.scene.entity(_s(best.get("target_id")))
    searches = _s(best.get("family")) == "check" and _s(best.get("check")) in {"search", "notice"}
    unsure = _s(best.get("family")) == "look" and float(best.get("confidence") or 0) < TRUSTED
    if not searches and not unsure and _s(best.get("family")) not in _OF_A_THING or aimed is not None and aimed.kind == "matter" \
            or best.get("asks") is True or not _READS.search(_OTHERS_READ.sub(" ", line.text)):
        return None
    said = {word for word in _words(line.text).split() if len(word) > 3}
    pack = _d(_sections.inventory_state_of(_d(_sections.player_state_of(line.simulation))))
    held = {_s(item.get("item_id")): len(said & {*_words(_s(item.get("name"))).split()})
            for item in map(_d, _l(pack.get("items"))) if _s(item.get("category")) == "quest"
            and not wards.read(line.simulation, item)[0]}  # a ward's words are kept by the reading of them, its own act
    named = [item for item, words in held.items() if words and words == max(held.values())]
    named = [item for item in named if item == _s(best.get("target_id"))] or named
    if len(named) != 1:
        return None
    return [{**best, "family": "look", "check": "", "target_id": named[0], "slots": {}, "confidence": max(TRUSTED + CLOSE, float(best.get("confidence") or 0))}]


@correction("I tell Dall I take on his bounty on the Boneworms")
def takes_on_their_quest(line: Line) -> list[dict[str, Any]] | None:
    """A quest taken on was aimed at the one who offers it, which is no quest: it became a word to them, and the captain
    said he had no such bounty. It is the quest they offer."""
    best = line.rows[0] if line.rows else {}
    does = _s(_d(best.get("slots")).get("quest_action"))
    if _s(best.get("family")) != "quest" or best.get("asks") is True or does not in {"", "active", "decline"}:
        return None
    aimed = line.scene.entity(_s(best.get("target_id")))
    offered = offered_by_them(line.simulation, aimed.entity_id, line.text) if aimed and aimed.kind == "person" and aimed.here else ""
    return [{**best, "target_id": offered, "second_target_id": "", "slots": {"quest_action": does} if does == "decline" else {}},
            *line.rows[1:]] if offered else None


@correction("I give the riding horse a pat and some of my ration")
def kind_to_a_beast(line: Line) -> list[dict[str, Any]] | None:
    """Something kind done for the hero's own horse was named an act of the animal rules, which offer none for it, and
    was asked back as though nobody could pat a horse. It is an act no rule covers, and simply happens."""
    best = line.rows[0] if line.rows else {}
    if _s(best.get("family")) != "animal" or best.get("asks") is True:
        return None
    if any(entity.kind == "animal" for entity in line.scene.entities):  # there is something the rules can do with one here
        return None
    return [{"family": "attempt", "confidence": best.get("confidence"), "slots": {}}, *line.rows[1:]]


@correction("We rush in on the side of the two Cutters against the hounds")
def joins_a_side(line: Line) -> list[dict[str, Any]] | None:
    """Help in others' fight was aimed at the faction the ones helped are of, whom the scene doesn't hold, and was told
    as "There is no such matter in your way now". It is the side the words name, or for the fight's rule to choose."""
    best = line.rows[0] if line.rows else {}
    aim = _s(best.get("target_id"))
    if _s(best.get("family")) != "wayside" or _s(_d(best.get("slots")).get("wayside")) != "help" or not aim or aim in line.here:
        return None
    for_them = {*_words(re.split(r"\b(?:against|from)\b", line.text, flags=re.I)[0]).split()} - {"the", "of", "and"}
    here = strangers_here(line.simulation)
    named = [people[0] for side in map(_d, _l(encounter_of(line.simulation).get("sides")))
             if (people := [_s(npc) for npc in _l(side.get("strangers")) if _s(npc) in here])
             and for_them & {*_words(_s(side.get("name"))).split()}]
    return [{**best, "target_id": named[0] if len(named) == 1 else ""}, *line.rows[1:]]


@correction("I speak to the warden")
def words_to_ids(line: Line) -> list[dict[str, Any]]:
    """What is meant by a word in place of an id; a growth choice is no thing of the scene, and stays as it is."""
    return [_with_ids(row, line.scene, line.text) if _s(row.get("target_id")) not in line.choices else row for row in line.rows]


__all__ = ["ability_not_talk", "joins_a_side", "kind_to_a_beast", "looks_about", "looks_at_what_stands_here", "looks_over_wares", "perk_by_name",
           "reads_the_wanted_board", "reads_what_they_hold", "serves_at_the_stall", "settings_meant", "sneaks_by_no_one", "takes_a_turn_back",
           "takes_on_their_quest", "whats_next", "words_to_ids", "works_the_cells_lock"]
