"""Corrections of lines on where somebody or something is, and on where the hero goes."""
from __future__ import annotations

import re
from dataclasses import replace

from app.apps.rpg.foundation.safe_values import safe_str as _s
from app.apps.rpg.foundation.state.party_book import active_members
from app.apps.rpg.rules.economy.property import home_market
from app.apps.rpg.rules.intent.reading import IntentCandidate, ReadingSlots
from app.apps.rpg.rules.ride_acts import asks_who_mends
from app.apps.rpg.rules.rides import definition_of, ride_id_of, ride_rows
from app.apps.rpg.session.turn.intent_asked import no_such_place as _no_such_place
from app.apps.rpg.session.turn.intent_line import Line, ModelReading, correction, settled, told, where_they_are
from app.apps.rpg.session.turn.intent_prompt import TRUSTED
from app.apps.rpg.session.turn.intent_scene import _MY_HOME, _town_meant, _towns_named
from app.apps.rpg.session.turn.naming import away_named, called, place_named, put_to_away, put_to_here

_ASKS_WHERE = re.compile(r"^\W*(?:(?:and|so|but)\s+)?where(?:'s|\u2019s|\s+(?:is|are|can|could|do|does|did|would|might|has|will))\b", re.I)
# "Where can I sleep here for the night?" asks for a thing to do, never where a person is; to find or meet one does.
_WHERE_TO_DO = re.compile(r"\bwhere\s+(?:can|could|do|does|might|would|should)\s+(?:i|we|one|you|a \w+)\s+(?!(?:find|meet|see|reach|catch|talk|speak)\b)", re.I)
_ASKS_THE_WAY = re.compile(r"\bhow (?:far|long) (?:is|away|to|will|would|does|do)\b|\bhow (?:(?:do|can|would) (?:i|we)|(?:i|we)(?: can| could| would)?|to) (?:get|go) (?:back )?to\b"
                           r"|\b(?:which|what(?:'s|\u2019s| is)(?: the)?) way (?:is|to)\b", re.I)
_SEEKS_A_BED = re.compile(r"\bwhere\s+(?:can|could|might|do|should)\s+(?:i|we)\s+(?:\w+\s+){0,2}?(?:sleep|bed down|(?:spend|stay|stop) (?:for )?the night|(?:get|rent|have) a (?:bed|bunk|cot))\b"
                          r"|\b(?:look|search|hunt)(?:ing)? (?:around |here )?for (?:a|some) (?:bed|bunk|cot|lodgings?|place to (?:sleep|stay))\b", re.I)
_SEEKS_CLOTHES = re.compile(r"\b(?:look|search|hunt|shop)(?:ing)? (?:around |here )?for (?:(?:a|some|any) )?(?:(?:warm|warmer|dry|thick|new|winter)(?:er)? )?"
                            r"(?:clothes|clothing|coats?|cloaks?|something (?:warm|warmer) to wear)\b"
                            r"(?=\s*(?:$|[.!?,;]|here\b|for\b|and (?:(?:buy|get)\b|(?:(?:an?|some|any|new|warm|thick|dry) )*"
                            r"(?:boots?|gloves|mittens|hats?|caps?|scar(?:f|ves)|shirts?|trousers|socks|furs?|clothes|clothing|coats?|cloaks?)\b)|(?:that )?(?:i|we) can\b|before\b|to (?:buy|wear)\b|"
                            r"(?:at|in|on|around|among|from|through) (?:(?!dead\b)\w+ ){0,3}?(?:stalls?|market|shops?|traders?|sellers?|tailors?)\b))"
                            r"|\b(?:what|which) (?:(?:warm|warmer|dry|thick|new|winter) )?(?:clothes|clothing|coats?|cloaks?) (?:can|could) (?:i|we) (?:buy|get)\b", re.I)
_SEARCHES = re.compile(r"^\W*(?:(?:i|we)(?:['\u2019]ll| will)? |let['\u2019]?s )?(?:search|explore|comb|scour|examine|investigate|look (?:over|through|around|in))\b", re.I)
_FROM_AFAR = re.compile(r"\b(?:towards?|in the direction of|from (?:here|afar|where (?:i|we))|at a distance|(?:in the|on the) (?:distance|horizon)|"
                        r"look(?:ing)? over (?:at|to)|(?:with|through|using) (?:my|the|a) (?:spyglass|telescope|field ?glass(?:es)?|binoculars|scope)|"
                        r"(?:look|examine|investigate)\b[^.!?]*\bfrom the (?:pier|shore|road|hill|window|boat|deck|ridge|street|door(?:way)?))\b", re.I)
_SETS_OUT = re.compile(r"\b(?:go|head|walk|travel|ride|drive|run|return|set (?:out|off)|make my way|take me)\b", re.I)


_RIDES_THERE = re.compile(r"^\W*(?:(?:i|we)(?:['\u2019]ll| will)?|let['\u2019]?s)\s+(?:\w+ly\s+)?(?:ride|gallop|trot)\s+(?:back\s+|on\s+|out\s+|home\s+)?(?:to|for|towards?)\b", re.I)


@correction("I ride to Ribfall Market", "move")
def ridden_there(line: Line) -> list[IntentCandidate] | None:
    """With the horses left at another place it was a walk, told once the hour was gone: whoever says they ride, and has
    a mount somewhere, means to ride (``slots.by``), and is told where it stands."""
    if not _RIDES_THERE.match(line.text) or not any(
            _s(definition_of(line.simulation, ride_id_of(row)).get("role")) == "mount" for row in ride_rows(line.simulation)):
        return None
    return [replace(row, slots=row.slots.model_copy(update={"by": "ride"})) if row.family == "move" and not row.slots.by else row
            for row in line.readings]


@correction("Ysolde, come with me; we ride to Ribfall Market", "party")
def set_out_together(line: Line) -> list[IntentCandidate] | None:
    """It was refused as "already travels with you", and nobody went anywhere: with one who is along, it is the journey."""
    first, place = line.readings[0], place_named(line.scene, line.text, near=True)
    if (not place or line.is_question or first.slots.kin or first.slots.romance or first.slots.parting or not _SETS_OUT.search(line.text)
            or first.target_id not in {_s(row.get("npc_id")) for row in active_members(line.simulation)}):
        return None
    return line.first_with(family="move", target_id=place, target_kind="place", second_target_id=None, slots=ReadingSlots())


def _asks_where(text: str) -> bool:
    return bool(_ASKS_WHERE.search(text)) and not _WHERE_TO_DO.search(text)


# "I look for Garth Ludd": somebody sought who isn't here, never the room looked over.
_LOOKS_FOR = re.compile(r"^\W*(?:(?:i|we)(?:['\u2019]ll| will)?\s+)?(?:(?:go|try)\s+(?:(?:to|and)\s+)?find|(?:(?:go|try)\s+(?:(?:to|and)\s+)?)?(?:look(?:ing)?\s+(?:around\s+|about\s+)?for|search(?:ing)?\s+(?:around\s+)?for|seek|track down))\b", re.I)


@correction("Where can I find Sabine Roux?")
def where_someone_is(line: Line) -> ModelReading | None:
    """It was an attempt that came to nothing, and "where is my mother now?" a try at recalling lore: where someone the
    hero knows of is at this hour is told, as when they set out for them. What is asked of someone here ("Where does
    Thorin live?") is theirs to answer: they may mean another of that name (npc-chatter.md, 6). "I look for Garth Ludd" seeks them as much, and was "I
    couldn't tell whom you are asking"."""
    if not (_asks_where(line.text) or _LOOKS_FOR.search(line.text)) or line.called:
        return None
    first = line.first
    them = line.scene.entity(first.target_id or "") if first is not None and first.family == "talk" else None
    if them is not None and them.kind == "person" and them.here:
        return None
    sought = line.scene.entity(away_named(line.scene, line.text) or (first.target_id if first else "") or "")
    return where_they_are(sought.entity_id) if sought is not None and sought.kind == "person" and not sought.here else None


@correction("Orik, how do I get to Valecourt?", "move")
def the_way_asked_of_them(line: Line) -> ModelReading | None:
    """It walked the hero there, hours in the rain: the way asked of somebody here is theirs to tell, and nobody sets out."""
    them = line.called or put_to_here(line.scene, line.text)
    return settled("talk", them, "person", asks=True) if them and _ASKS_THE_WAY.search(line.text) else None


@correction("Where is the certificate booth?", "look", "move", "check")
def the_way_asked(line: Line) -> ModelReading | None:
    """Of a place a quest had named, it was an attempt that came to nothing: how far it is and which way is told, and no
    time passes."""
    if not (_asks_where(line.text) or _ASKS_THE_WAY.search(line.text)) or line.called:
        return None
    sought = line.scene.entity(line.readings[0].target_id or "")
    if sought is None or sought.kind != "place" or sought.entity_id == line.scene.place_id:
        return None
    return settled("look", sought.entity_id, "place", reason="asks_the_way")


@correction("Who around here could mend my broken e-bike?")
def who_mends(line: Line) -> ModelReading | None:
    """It looked round the room and told who was in it."""
    if not line.readings or not line.to_no_one or not asks_who_mends(line.simulation, line.text):
        return None
    return settled("look", reason="asks_who_mends")


@correction("Where can I sleep around here?")
def bed_sought(line: Line) -> ModelReading | None:
    """Said to no one by name: it was a try with what was at hand, and "I look for a bed" had a barkeep who lets none
    list her drinks. It is told who here lets one, or who does by day."""
    return told("beds") if line.to_no_one and _SEEKS_A_BED.search(line.text) else None


@correction("I walk back to my room at the Sump Levels", "move")
def town_on_the_move(line: Line) -> ModelReading | None:
    """It went half an hour the other way, to a slip next door: a district is no place of the scene, and the reading
    took one that was."""
    town = _town_meant(line.simulation, line.scene, line.text)
    if not town:
        return None
    return ModelReading(reading=line.first_with(target_id=town, target_kind="place",
                                                confidence=max(TRUSTED, line.readings[0].confidence))[0])


@correction("I ask Zada Nwosu what Ysolt wanted from her")
def put_to_someone_away(line: Line) -> ModelReading | None:
    """With Zada gone home, it was an attempt that came to nothing, told as if she stood there: said to someone
    elsewhere, it is told where they are."""
    if line.first is not None and line.first.family not in {"talk", "status", "look", "check"}:
        return None
    to = put_to_away(line.scene, line.text)
    return where_they_are(to) if to else None


@correction("I look for warm clothing at the stalls")
def clothes_sought(line: Line) -> ModelReading | None:
    """Everything the street sells was listed, food first; asked by a hero who sleeps cold, it is what there is to wear."""
    return told("clothes") if line.to_no_one and _SEEKS_CLOTHES.search(line.text) else None


@correction("I search the cutter's shed past the far outskirts")
def searched_elsewhere(line: Line) -> ModelReading | None:
    """What is to be searched is at a place the hero isn't at, and nothing was made of the line: they go there first."""
    row = line.rows[0] if line.rows and not line.is_question and not line.foes else {}
    place = line.scene.entity(_s(row.get("target_id"))) if _s(row.get("family")) in {"explore", "look", "check"} else None
    if place is None or place.kind != "place" or place.entity_id == line.scene.place_id:
        return None
    if _s(row.get("family")) == "explore" and place_named(line.scene, line.text, near=True) != place.entity_id:
        return settled("explore")  # "I look for what the forger left behind": no place but this one was named
    return settled("move", place.entity_id, "place") if _SEARCHES.match(line.text) and not _FROM_AFAR.search(line.text) else None


@correction("What can I sell you, Oren?")
def called_someone_away(line: Line) -> ModelReading | None:
    """With Oren across the city, it was played as an attempt that came to nothing: called by name, someone elsewhere is
    not here, and no one else is asked in their place."""
    if not line.asked or line.called or put_to_here(line.scene, line.text):
        return None
    away = called(line.scene, line.text, here=False)
    return where_they_are(away) if away else None


@correction("We walk to Lantern Market", "move")
def no_such_place(line: Line) -> ModelReading | None:
    """A walk to a name nothing the hero knows of has: what they mean is asked."""
    nowhere = "" if line.foes else _no_such_place(line.scene, line.text)
    return ModelReading(question=nowhere, question_about="move") if nowhere else None


@correction("I go back to the Undertone, by the quickest way")
def place_by_name(line: Line) -> ModelReading | None:
    """It was asked where in the Undertone: the line said where."""
    going = line.about == "move" or line.about == "" and _SETS_OUT.search(line.text) is not None
    place = place_named(line.scene, line.text, near=True) if going and not line.is_question else ""
    return settled("move", place, "place") if place else None


@correction("I head to the Sump Levels")
def town_by_name(line: Line) -> ModelReading | None:
    """A town or a district named, and asked back: it is gone to by the place of it that comes first."""
    if line.about != "move" and (line.about or not _SETS_OUT.search(line.text)):
        return None
    town = _town_meant(line.simulation, line.scene, line.text)
    return settled("move", town, "place") if town else None


@correction("I go to Inspector Vale")
def away_by_name(line: Line) -> ModelReading | None:
    """It was asked where to find them, which the game knows: looking for someone who isn't here says where they are at
    this hour (``resolution._not_here``)."""
    if line.about not in {"", "move", "talk", "look"} or line.is_question:
        return None
    away = away_named(line.scene, line.text)
    return where_they_are(away) if away else None


@correction("I go home")
def already_home(line: Line) -> ModelReading | None:
    """Said in the town their own house is in, it was "no such place to go to from here"."""
    from app.apps.rpg.rules.economy.market_trade import market_here, market_name

    town = home_market(line.simulation) if line.about == "move" and _MY_HOME.search(line.text) else ""
    if not town or town != market_here(line.simulation) or _towns_named(line.simulation, line.text):
        return None
    return ModelReading(question=f"You are home already: your own place is here in {market_name(line.simulation, town)}. "
                                 "What will you do there?", question_about=line.about)


@correction("I go on to the Forge Quarter")
def already_in_town(line: Line) -> ModelReading | None:
    """Said on its docks, it was "a place I can't reach from here"."""
    from app.apps.rpg.rules.economy.market_trade import market_here, market_name

    town = market_here(line.simulation) if line.about == "move" else ""
    if not town or _towns_named(line.simulation, line.text) != [town]:
        return None
    place = line.scene.entity(line.scene.place_id)
    at = f", at {place.names[0]}" if place and place.names else ""
    return ModelReading(question=f"You are in {market_name(line.simulation, town)} now{at}. Where in it do you mean to go?",
                        question_about=line.about)


__all__ = ["already_home", "already_in_town", "away_by_name", "bed_sought", "called_someone_away", "clothes_sought", "no_such_place", "place_by_name",
           "put_to_someone_away", "ridden_there", "searched_elsewhere", "set_out_together", "the_way_asked", "the_way_asked_of_them",
           "town_by_name", "town_on_the_move", "where_someone_is", "who_mends"]
