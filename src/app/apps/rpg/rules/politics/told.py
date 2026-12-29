"""What anyone here could say of who governs, and of the offices that stand open (politics.md, section 21). Pure.

A question of power put to no one ("Who governs here?", "How could I get an office?") is answered from the polity card
(``card.polity_card``: holders the hero hasn't met by their office alone) and the ways into an office that
``government.offers`` opens: to serve under a ruler who trusts the hero, to stand with a bloc behind them, to buy a
board's shares. The bloc that would back someone is public; what it takes to win one of its people is not a number.
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules import routines
from app.apps.rpg.rules.crime.law import today
from app.apps.rpg.rules.economy.trade import coins
from app.apps.rpg.rules.politics import corporate, posts, resistance, succession, war
from app.apps.rpg.foundation.state import politics_book as S
from app.apps.rpg.rules.politics.sitting import SEAT_KINDS, hero_will
from app.apps.rpg.rules.wording import does, sentence, the
from app.apps.rpg.foundation.state.settlements import settlement_of
from app.apps.rpg.foundation.state.authorities import OCCUPIER, occupier_of, sovereign_of

HERO = S.HERO

_GROUND = r"(?:city|town|village|district|ward|levels|quarter|settlement|region|realm|kingdom|land|streets|laws?|here)"
# An occupied place's own words: "the occupation", never "your occupation" or "the resistance to poison".
_OCCUPIED = (r"(?:\b(?:the|this|an?|any)\s+(?:occupation|occupiers?|uprising|rising|resistance)\b(?!\s+(?:to|of|price|sun|moon|tide|water)s?\b)"
             r"|\b(?:weaken|beat|against|drive out|throw out|rid of|fight)\s+the\s+garrison\b)")
# The hero's own seat, by any council's name: "my seat on the Gate-Captains' Bench", never the seat they sit down in.
_MY_SEAT = (r"\b(?:what|how|which|when|can|does)\b.{0,60}\bmy\s+(?:\w+\s+){0,2}?seat\s+"
            r"(?:(?:on|in) (?:the|its|their)\b.{0,40}\b(?:let|lets|give|gives|mean|means|do|allow|allows|for|worth|entitle|entitles)\b"
            r"|(?:let|give|mean|allow|entitle)s?\b)")
_ASKS = re.compile(
    r"\bwho\s+(?:\w+\s+){0,2}?(?:governs?|rules?)\b"
    r"|\bwho(?:'s| is)?\s+(?:\w+\s+){0,2}?(?:runs?|controls?|in charge of)\s+(?:the |this |these )?" + _GROUND + r"\b"
    r"|\bwho\s+(?:makes?|sets?|passes)\s+the\s+(?:laws?|rules|decisions)\b"
    r"|\b(?:who|what|which)\b.{0,60}\b(?:holds?|has|have)\s+(?:the\s+|any\s+|real\s+)?(?:power|authority|office)\b"
    r"|\b(?:who|which)\b.{0,40}\bat war\b"
    r"|\b(?:how|what|any|who)\b.{0,40}\b(?:news|word|goes|going|winning|losing|latest|stands?|hear|heard|happening)\b.{0,30}\bwar\b"
    r"|\b(?:how|who|what)\b.{0,30}\bwar\b.{0,20}\b(?:go|goes|going|stands?|winning|over|about)\b"
    r"|\bwho(?:'s| is)\s+(?:winning|losing)\b"
    r"|\b(?:what|how|who|when|can|is|are)\b.{0,60}\b(?:siege|besieg\w+)\b"
    r"|\b(?:what|how)\b.{0,20}\bcan i\b.{0,40}\b(?:war|army|armies|siege|battle)\b"
    r"|\b(?:what|how|who|when|can|could|will|is|are)\b.{0,60}" + _OCCUPIED
    + r"|\b(?:how|where|what|which|are|is)\b.{0,60}\b(?:an?|any|public|political|vacant|open)\s+"
    r"(?:\w+\s+)?(?:office|offices|council seats?|seats? on)\b"
    r"|\b(?:what|which|any)\b.{0,30}\b(?:offices?|seats?|posts?)\b.{0,20}\b(?:do i|have i|am i|i)\b"
    r"|\bdo i (?:hold|have)\b.{0,30}\b(?:offices?|seats?)\b"
    r"|\b(?:what|how|which|did|has|have)\b.{0,40}\b(?:councils?|boards?|sittings?|sessions?)\b.{0,30}\b(?:decided?|deciding|votes?|voted|voting|settled?|ruled?|passe?d?|come to)\b"
    r"|\b(?:what|how|which)\b.{0,60}\b(?:decide|deciding|vote|voting|settle|rule)\b.{0,30}\b(?:councils?|boards?|sittings?|sessions?)\b"
    r"|" + _MY_SEAT + r"|\b(?:what|how|which|when|can)\b.{0,60}\bmy\s+(?:\w+\s+){0,3}?(?:office|council seat|vote)\b"
    r"|\b(?:what|when|where|how)\b.{0,20}\b(?:can|do|may|could) i\b.{0,20}\bvote\b", re.IGNORECASE | re.DOTALL)


_SHARES = re.compile(
    r"\b(?:how much|what|which|who|would|could|can|will|do|does)\b.{0,60}\b(?:ask|want|sell|buy|cost|price|worth|part|hold)\w*\b"
    r".{0,40}\bshares\b"
    r"|\b(?:what|how|which|when|can|do|does)\b.{0,60}\bmy\s+(?:\w+\s+){0,2}?(?:shares|board seats?|seats? on the board)\b"
    r"|\bshares\b.{0,60}\b(?:cost|worth|price|sell|buy|for sale)\b", re.IGNORECASE | re.DOTALL)


def asked_of_shares(text: str) -> bool:
    """Whether a question is of a corporation's shares: who holds them, and for what they would sell."""
    return bool(text.rstrip(" \"\u201d").endswith("?") and _SHARES.search(text))


_WAR = re.compile(_OCCUPIED + r"|\bwar\b|\b(?:siege|besieg\w+)\b|\b(?:winning|losing)\b", re.IGNORECASE)
_SITTING = re.compile(r"\b(?:decided?|deciding|votes?|voted|voting|settled?|ruled?|passe?d?|come to)\b", re.IGNORECASE)
_SAT = re.compile(r"\b(?:councils?|boards?|sittings?|sessions?)\b", re.IGNORECASE)


def topic_of(text: str) -> str:
    """What a question of rule asks to be told: "How goes the war?" and "What did Helix's board decide?" were each
    answered with the whole of who governs here."""
    if asked_of_shares(text):
        return "shares"
    if _WAR.search(text):
        return "war"
    if re.search(_MY_SEAT, text, re.IGNORECASE | re.DOTALL):
        return "rule"  # what they hold and what it lets them do are told there, with the next sitting
    return "sittings" if _SITTING.search(text) and _SAT.search(text) else "rule"


def _office_said(text: str, title: str) -> re.Match[str] | None:
    """Where a line says an office's title; a title of one word ("Chair") only as it is written, so that a chair to sit
    on is none."""
    return re.search(r"\b(?:the\s+)?" + re.escape(title) + r"(?!\w)", text,
                     re.IGNORECASE if " " in title.strip() else 0) if title.strip() else None


def offices_read(simulation: Mapping[str, Any], text: str) -> str:
    """The line with the offices it names by title put as a line without the title would have them: the hero's own as
    "my seat", or "my office", and another's seat as "the council". "What can I do as a member of the Gate-Captains'
    Bench?", asked by one of its members, was answered with their quests."""
    said = text.replace("\u2019", "'")
    for _, row in sorted(S.polities(simulation).items()):
        for _, office in sorted(_d(_d(row).get("offices")).items()):
            office = _d(office)
            title, seat = _s(office.get("title")).replace("\u2019", "'"), _s(office.get("kind")) == "seat"
            own = _s(office.get("holder")) == HERO
            if not (own or seat) or not (at := _office_said(said, title)):
                continue
            asked = own and re.search(r"\b(?:i|me|my)\b", said, re.IGNORECASE)
            read = "the council" if not asked else "my council seat" if seat else "my office"
            said = said[:at.start()] + read + said[at.end():]
    return said


def polity_named(simulation: Mapping[str, Any], text: str) -> str:
    """The polity a question names, by its name or the first word of it no other polity's name has."""
    names = {pid: re.findall(r"\w+", _s(_d(row).get("name")).casefold()) for pid, row in sorted(S.polities(simulation).items())}
    said = re.findall(r"\w+", text.casefold().replace("\u2019", "'").replace("'s", ""))
    for pid, words in names.items():
        if words and " ".join(words) in " ".join(said):
            return pid
    for pid, row in sorted(S.polities(simulation).items()):
        if any(_office_said(text.replace("\u2019", "'"), _s(_d(office).get("title")).replace("\u2019", "'"))
               for office in _d(_d(row).get("offices")).values()):
            return pid
    for pid, words in names.items():
        own = next((word for word in words if word not in ("the", "of", "house")), "")
        if own in said and sum(own in others for others in names.values()) == 1:
            return pid
    return ""


# A question told as something done: "I look at what the council will decide."
_LOOKS = re.compile(r"\s*i\s+(?:look (?:at|up|over|into)|check|review|go over|think over|find out|wonder|(?:want|would like|need) to know)"
                    r"\s+(?:what|how|which|who|when)\b", re.IGNORECASE)


def asked_of_rule(text: str) -> bool:
    """Whether a question is of who governs, how an office is come by, or a corporation's shares."""
    asks = text.rstrip(" \"\u201d").endswith("?") or _LOOKS.match(text)
    return bool(asks and _ASKS.search(text)) or asked_of_shares(text)


def _and(parts: list[str]) -> str:
    return ", ".join(parts[:-1]) + f" and {parts[-1]}" if len(parts) > 1 else "".join(parts)


def _allows(simulation: Mapping[str, Any], polity_id: str, office: Mapping[str, Any]) -> str:
    """How a seat's vote stands now, as the end of its line: "What does my office as councillor let me do?" was
    answered with every faction's regard. ``posts.said`` follows with what the office is."""
    from app.apps.rpg.rules.politics import government

    if _s(office.get("kind")) != "seat" or not government.council_seat(simulation, polity_id):
        return ""
    return _before(simulation, polity_id, ": a vote")


def _before(simulation: Mapping[str, Any], polity_id: str, votes: str) -> str:
    """How a seat's vote is given, and what is before its next sitting."""
    from app.apps.rpg.rules.politics.day import proposal_words

    row = S.polity(simulation, polity_id)
    matter = _d(row.get("matter"))
    brought = [proposal_words(simulation, polity_id, name) for name in dict.fromkeys(
        (_s(matter.get("proposal")), _s(matter.get("alternative")))) if name]
    before = f"; before it now: {' or '.join(brought)}" if brought else ""
    if brought and (will := hero_will(row, _s(matter.get("issue")))) is not None:
        before += f" (you vote {'for ' + proposal_words(simulation, polity_id, will) if will else 'against it all'})"
    return f"{votes} at its sittings, given on its ground beforehand and not counted where you give none{before}"


def vote_asked(simulation: Mapping[str, Any], choice: str, text: str) -> str:
    """Which way the hero votes, asked back with what their council has before it, when a line votes for something the
    sitting isn't on ("I vote for paying the bounty"); "" when the line isn't a vote of theirs."""
    from app.apps.rpg.rules.politics.day import proposal_words

    _prefix, _, rest = choice.partition(":")
    kind, _, rest = rest.partition(":")
    polity_id = next((pid for pid in S.polities(simulation) if rest.startswith(f"{pid}:")), "")
    matter = _d(S.polity(simulation, polity_id).get("matter")) if polity_id else {}
    brought = [f"for {proposal_words(simulation, polity_id, name)}" for name in dict.fromkeys(
        (_s(matter.get("proposal")), _s(matter.get("alternative")))) if name]
    if kind not in ("decide", "order") or not brought or not re.search(r"\bvot(?:e[sd]?|ing)\b", text, re.IGNORECASE):
        return ""
    council = _s(S.polity(simulation, polity_id).get("name")) or polity_id
    return (f"{council[:1].upper()}{council[1:]} will decide only on what is before the sitting. "
            f"Do you vote {', '.join(brought)}, or against it all?")


def last_decision(simulation: Mapping[str, Any], polity_id: str) -> dict[str, Any]:
    """The latest decision a polity's sitting came to, of those kept; {} when nothing was pressed at any."""
    rows = [_d(row) for row in S.part(simulation, "decisions").values() if _s(_d(row).get("polity")) == polity_id
            and _s(_d(row).get("outcome")) != "nothing pressed"]
    return max(rows, key=lambda row: int(row.get("day") or 0), default={})


def decision_words(simulation: Mapping[str, Any], polity_id: str, decision: Mapping[str, Any], *,
                   vote_only: bool = False) -> str:
    """What a sitting came to and how the hero's own vote fell in it; with ``vote_only``, the vote alone ("" when the
    hero has none there)."""
    from app.apps.rpg.rules.politics.day import proposal_words
    from app.apps.rpg.rules.word.world import sitting_line

    row = S.polity(simulation, polity_id)
    name = _s(row.get("name")) or polity_id
    vetoed = _s(decision.get("vetoed"))
    line = (f"The ruler of {name} vetoes {proposal_words(simulation, polity_id, vetoed)}." if vetoed
            else sitting_line(simulation, polity_id, decision))
    votes = _d(decision.get("votes"))
    seats = [HERO, *(office_id for office_id, office in sorted(_d(row.get("offices")).items())
                     if _s(_d(office).get("holder")) == HERO and _s(_d(office).get("kind")) in SEAT_KINDS)]
    cast = next((_s(votes[seat]) for seat in seats if seat in votes), "")
    if cast in ("for", "against"):
        own = f"Your vote was {cast} it." if vetoed or _s(decision.get("outcome")) == "passed" else "Your vote was counted."
    else:
        own = "You gave no vote." if votes and (len(seats) > 1 or HERO in votes) else ""
    return own if vote_only else f"{line} {own}".strip()


def own_offices(simulation: Mapping[str, Any]) -> list[str]:
    """What the hero holds and stands for: offices, and shares where they are a corporation's."""
    lines = []
    for pid, row in sorted(S.polities(simulation).items()):
        row = _d(row)
        name = _s(row.get("name"))
        offices = _d(row.get("offices"))
        for office_id, office in sorted(offices.items()):
            title = _s(_d(office).get("title")) or office_id
            if _s(_d(office).get("holder")) == HERO:
                lines.append(f"You hold the office of {title} in {name}{_allows(simulation, pid, _d(office))}. "
                             + posts.said(row, office_id))
            elif _s(_d(_d(row.get("backed")).get(office_id)).get("candidate")) == HERO:
                lines.append(f"You stand for the office of {title} in {name}; it is decided at the day's close.")
        if shares := int(_d(row.get("shares")).get(HERO) or 0):
            lines.append(f"You hold {shares} of {name}'s shares.")
    return lines


def rule_told(simulation: Mapping[str, Any]) -> list[str]:
    """Who governs where the hero stands, what it is deciding, whom it fights, and the offices open to be sought."""
    from app.apps.rpg.rules.politics.card import polity_card

    if not S.has_politics(simulation):
        return ["No one could tell you of any government here."]
    own = own_offices(simulation) or ["You hold no office."]
    world = _d(_sections.world_model_of(simulation))
    location = routines.hero_location(simulation)
    here = settlement_of(world, location) or location
    npcs = _d(world.get("npcs"))
    met = {npc: _s(_d(npcs.get(npc)).get("name")) or npc
           for npc in _d(simulation.get("relationship_state")) if npc in npcs}
    groups = {_s(_d(row).get("id")): _s(_d(row).get("name"))
              for row in (*(world.get("factions") or ()), *(world.get("groups") or ()))}
    card = _d(polity_card(simulation, here, met=met, names=groups))
    place = _s(_d(_d(world.get("locations")).get(here)).get("name")) or "this place"
    if not card.get("sovereign"):
        return [f"No one governs {place}.", *own, *_ways_in(simulation, "")]
    sovereign = card["sovereign"][:1].upper() + card["sovereign"][1:]
    lines = [f"{sovereign} {does(sovereign, 'governs')} {place}" + (f": {card['form']}." if card.get("form") else ".")]
    if card.get("differs"):
        lines += _differs(place, card["differs"])
    named = [f"{row['office']} ({row['name']})" for row in card.get("holders") or () if row.get("name")]
    unmet = [_s(row.get("office")) for row in card.get("holders") or () if not row.get("name") and not row.get("vacant")]
    if named:
        lines.append("Of its offices you know " + ", ".join(named) + ".")
    if unmet:
        lines.append("Held by people you haven't met: " + ", ".join(dict.fromkeys(unmet)) + ".")
    if tier := _s(_d(card.get("legitimacy")).get("tier")):
        lines.append(f"Its {_s(_d(card.get('legitimacy')).get('word')) or 'legitimacy'} is {tier}.")
    if wars := card.get("wars"):
        lines.append(f"It is at war with {_and([_s(name) for name in wars])}.")
        lines += wars_told(simulation, sovereign_of(simulation, here), here)
    if sitting := _d(card.get("sitting")):
        ahead = int(sitting.get("day") or 0) - today(simulation)
        when = "today" if ahead <= 0 else "tomorrow" if ahead == 1 else f"in {ahead} days"
        lines.append(f"It next sits {when}" + (f", on {sitting['matter']}." if sitting.get("matter") else "."))
    lines += _decided(simulation, (sovereign_of(simulation, here), *_mine(simulation)))
    return [*lines, *own, *_ways_in(simulation, sovereign_of(simulation, here))]


def _differs(place: str, rows: Iterable[Mapping[str, Any]]) -> list[str]:
    """Who holds what of a place its sovereign does not: each holder once, an occupier said as one (the playtest:
    "Helix Meridian holds its law and Helix Meridian holds its occupier")."""
    held: dict[str, list[str]] = {}
    for row in rows:
        held.setdefault(_s(row.get("holder")), []).append(_s(row.get("authority")))
    lines = []
    for holder, kinds in held.items():
        rest = [kind.replace("_", " ") for kind in kinds if kind != OCCUPIER]
        over = f" and holds its {_and(rest)}" if rest else ""
        lines.append(f"{sentence(holder)} occupies {place}{over}." if OCCUPIER in kinds else
                     f"{sentence(holder)} holds its {_and(rest)}.")
    return lines


def _decided(simulation: Mapping[str, Any], polities: Iterable[str]) -> list[str]:
    lines = []
    for polity_id in dict.fromkeys(polities):
        if decision := last_decision(simulation, polity_id):  # what a sitting came to, asked of it, was told by no one
            ago = today(simulation) - int(decision.get("day") or 0)
            when = "Today" if ago <= 0 else "Yesterday" if ago == 1 else f"{ago} days ago"
            lines.append(f"{when}: {decision_words(simulation, polity_id, decision)}")
    return lines


def _here(simulation: Mapping[str, Any]) -> str:
    location = routines.hero_location(simulation)
    return settlement_of(_d(_sections.world_model_of(simulation)), location) or location


_OF_SITTINGS = re.compile(r"\b(?:councils?|sittings?|sits?|session|petition\w*|agenda|votes?|voted|voting|lev(?:y|ies))\b", re.IGNORECASE)
_DECIDED_ON = re.compile(r"\bdeci(?:de|ded|sion|sions)\b", re.IGNORECASE)


def _offices_told(simulation: Mapping[str, Any], polity_id: str, *, by_local: bool = False) -> str:
    """Who holds a polity's offices and where each is found, for one who would put something to it: those the hero has
    met by their names, and everyone as a local knows them, with the offices that stand empty (``by_local``: a captain
    asked which seats of his own council stood empty couldn't say)."""
    world = _d(_sections.world_model_of(simulation))
    npcs, places = _d(world.get("npcs")), _d(world.get("locations"))
    row, here, met = S.polity(simulation, polity_id), _here(simulation), _d(simulation.get("relationship_state"))
    held = []
    for office_id, office in sorted(_d(row.get("offices")).items()):
        holder, title = S.acting(_d(office)), _s(_d(office).get("title")) or office_id
        if not holder or not succession.alive(simulation, holder):
            continue
        home = _s(_d(npcs.get(holder)).get("location_id"))
        at = settlement_of(world, home) or home
        name = _s(_d(npcs.get(holder)).get("name"))
        who = ("the hero" if by_local else "you") if holder == HERO else name if by_local or holder in met else "someone you haven't met"
        where = "" if holder == HERO or not at else ", here" if at == here else f", at {_s(_d(places.get(at)).get('name')) or at}"
        held.append(f"{title}: {who}{where}")
    polity = _s(row.get("name")) or polity_id
    empty = [_s(_d(_d(row.get("offices")).get(office_id)).get("title")) or office_id
             for office_id in succession.open_offices(simulation, polity_id)] if by_local else []
    stands = (f" Empty: {', '.join(empty)}." if empty else " None of its offices stands empty.") if by_local else ""
    if not held:
        return f"Nobody holds an office in {polity} whom it could be put to.{stands}"
    return f"What {polity} {does(polity, 'is')} to decide is put to those who hold its offices, face to face. {'; '.join(held)}.{stands}"


def sittings_known(simulation: Mapping[str, Any], speaker_id: str, text: str) -> dict[str, Any]:
    """What ``speaker_id`` can say of a council's sitting that a line speaks of: of the one it names, else of the one that
    governs here, where they live on its ground or are of it (the Hollowmere playthrough: an archivist of the Guild knew
    nothing of the sitting his Guild had cried that morning; a captain whose council had raised a levy on the hero's vote
    knew of no vote). {} when the line speaks of none, or it is none of theirs."""
    if not S.has_politics(simulation):
        return {}
    named = polity_named(simulation, text)
    if not _OF_SITTINGS.search(text) and not (named and _DECIDED_ON.search(text)):
        return {}
    sovereign = sovereign_of(simulation, _here(simulation))
    polity_id = named or sovereign
    if not polity_id or (polity_id != sovereign and speaker_id not in succession.members(simulation, polity_id)):
        return {}
    sat = " ".join(sittings_told(simulation, polity_id)).replace("Your vote was", "The hero's vote was").replace(
        "You gave no vote", "The hero gave no vote")  # "your" would be the speaker's own
    if _decided(simulation, [polity_id]):
        sat += " What a sitting has decided is settled, and isn't voted on again."
    return {"council": _s(S.polity(simulation, polity_id).get("name")) or polity_id,
            "is": " ".join(filter(None, [sat, _offices_told(simulation, polity_id, by_local=True),
                                         _between_holders(simulation, polity_id, speaker_id)]))}


def _between_holders(simulation: Mapping[str, Any], polity_id: str, speaker_id: str) -> str:
    """What is before a sitting, as one who holds an office there may tell the hero who holds another: a captain kept
    the matter from a captain with a vote on it ("until you give me a better reason than curiosity"). How the speaker
    votes stays theirs to tell."""
    from app.apps.rpg.rules.politics.day import proposal_words

    row = S.polity(simulation, polity_id)
    holders = {_s(_d(office).get("holder")) for office in _d(row.get("offices")).values()}
    matter = _d(row.get("matter"))
    brought = [proposal_words(simulation, polity_id, name) for name in dict.fromkeys(
        (_s(matter.get("proposal")), _s(matter.get("alternative")))) if name]
    if not brought or not {HERO, speaker_id} <= holders:
        return ""
    return (f"Before the sitting is {' or '.join(brought)}: no secret from the hero, who holds an office there as "
            "they do and is due to be told it when they ask.")


_PETITIONS = re.compile(r"\bpetition(?:s|ed|ing)?\b", re.IGNORECASE)


def petition_elsewhere(simulation: Mapping[str, Any], text: str) -> str:
    """The polity a line petitions that nobody here can take a petition for, "" when somebody here can or it petitions
    none: the act needs an office's holder present, and nothing said so."""
    from app.apps.rpg.rules.politics.acts import holders_here

    if not S.has_politics(simulation) or not _PETITIONS.search(text):
        return ""
    present = {polity_id for polity_id, _office, _npc in holders_here(simulation)}
    named = polity_named(simulation, text)
    meant = named or ("" if present else sovereign_of(simulation, _here(simulation)))
    return meant if meant and meant not in present else ""


def petition_told(simulation: Mapping[str, Any], polity_id: str) -> list[str]:
    """Where a petition to a polity goes, when nobody here holds an office in it."""
    return [f"Nobody here can take a petition to {_s(S.polity(simulation, polity_id).get('name')) or polity_id}.",
            _offices_told(simulation, polity_id), *sittings_told(simulation, polity_id)]


def sittings_told(simulation: Mapping[str, Any], named: str = "") -> list[str]:
    """What the last sitting came to, and when the next one is: of the polity named, else of the one that governs
    here and of those the hero has a vote in."""
    from app.apps.rpg.rules.politics.day import ISSUE_WORDS

    polities = [named] if named else [pid for pid in dict.fromkeys((sovereign_of(simulation, _here(simulation)),
                                                                    *_mine(simulation))) if pid]
    lines = []
    for polity_id in polities:
        row = S.polity(simulation, polity_id)
        name = _s(row.get("name")) or polity_id
        lines += _decided(simulation, [polity_id]) or [f"No sitting of {name} that anyone remembers decided anything."]
        lines += _levies(simulation, polity_id)
        if (ahead := int(row.get("next_sitting") or 0) - today(simulation)) >= 0 and row.get("next_sitting"):
            when = "today" if not ahead else "tomorrow" if ahead == 1 else f"in {ahead} days"
            issue = _s(_d(row.get("matter")).get("issue"))
            on = ISSUE_WORDS.get(issue, issue)
            lines.append(f"{sentence(name)} next {does(name, 'sits')} {when}" + (f", on {on}." if on else "."))
    return lines or ["No council or board sits here."]


def _levies(simulation: Mapping[str, Any], polity_id: str) -> list[str]:
    """The fighters a polity has called up and not sent to a war: a levy its council voted for was raised, and neither
    the hero who voted for it nor their captain could say what came of it."""
    places, lines = _d(_sections.world_model_of(simulation)).get("locations"), []
    for _, force in sorted(war.forces(simulation).items()):
        if _s(force.get("polity")) != polity_id or _s(force.get("war")):
            continue
        where = _s(_d(_d(places).get(_s(force.get("at")))).get("name"))
        waits = int(force.get("ready") or 0) - today(simulation)
        lines.append(f"Its levy is {war.BAND * int(force.get('strength') or 0)} strong" + (f", at {where}" if where else "") + (
            "." if waits <= 0 else f", and ready {'tomorrow' if waits == 1 else f'in {waits} days'}."))
    return lines


def war_told(simulation: Mapping[str, Any]) -> list[str]:
    """How the wars stand of whoever governs here and of those the hero has an office or shares in."""
    here = _here(simulation)
    lines: list[str] = []
    named: set[str] = set()  # a war between two the hero has a part in is told once
    for polity_id in dict.fromkeys((sovereign_of(simulation, here), *_mine(simulation))):
        foes = [_s(S.polity(simulation, foe).get("name")) or foe for row in war.wars(simulation).values()
                if polity_id in (sides := [_s(row.get("a")), _s(row.get("b"))]) for foe in sides if foe != polity_id and foe not in named]
        if foes:
            named.add(polity_id)
            lines += [f"{sentence(_s(S.polity(simulation, polity_id).get('name')))} is at war with {_and(foes)}.",
                      *wars_told(simulation, polity_id, here)]

    return [*dict.fromkeys(lines), *resistance.told(simulation, here), *_acts_open(simulation)] or ["No one who governs here is at war."]


def wars_told(simulation: Mapping[str, Any], polity_id: str, here: str) -> list[str]:
    """How each war of ``polity_id`` stands, as anyone in its streets could say: what it is over, the battles won, the
    places besieged and taken, and a force standing here (what an army that is elsewhere means to do is not known)."""
    places = _d(_sections.world_model_of(simulation)).get("locations")
    called = lambda place: _s(_d(_d(places).get(place)).get("name")) or "a place"  # noqa: E731
    name = lambda pid: _s(_d(S.polity(simulation, pid)).get("name")) or pid  # noqa: E731
    armies = war.forces(simulation)
    lines = []
    for war_id, row in sorted(S.part(simulation, S.WARS).items()):
        row = _d(row)
        sides = _s(row.get("a")), _s(row.get("b"))
        if _s(row.get("state")) != "on" or polity_id not in sides:
            continue
        aim, occupied = _s(row.get("place")), _d(row.get("occupied"))
        taken = _s(_d(occupied.get(aim)).get("by")) == sides[0]
        over = (f"{name(sides[0])} has taken {called(aim)}, which it came for" if taken else
                f"{name(sides[0])} means to take {called(aim)}" if aim else f"{name(sides[0])} began it")
        won = [(side, int(_d(row.get("won")).get(side) or 0)) for side in sides]
        fought = "; ".join(f"{name(side)} has won {count} {'battle' if count == 1 else 'battles'}" for side, count in won if count)
        line = f"{over}; {fought or ('no battle was fought for it' if taken else 'no battle has been fought yet')}."
        lines.append(line[:1].upper() + line[1:])
        lines += [f"{called(_s(_d(siege).get('place')))} is under siege{_falls(simulation, _d(siege), armies)}."
                  for _, siege in sorted(S.part(simulation, S.SIEGES).items())
                  if _s(_d(armies.get(_s(_d(siege).get("by")))).get("polity")) in sides]
        lines += [f"{called(place)} is occupied by {name(_s(_d(held).get('by')))}." for place, held in sorted(occupied.items())]
        lines += [f"A force of {name(_s(force.get('polity')))} stands here, {war.BAND * int(force.get('strength') or 0)} strong."
                  for _, force in sorted(armies.items()) if _s(force.get("war")) == war_id and _s(force.get("at")) == here]
        lines += marching(simulation, here, war_id)
    return lines


def soldiers_here(simulation: Mapping[str, Any], location: str) -> list[str]:
    """The soldiers anyone sees on coming into a place at war (the playtest: a street taken that night by a host of a
    hundred and fifty was told as any morning's, fried eel and all): who besieges it, who holds it, or whose they are."""
    armies = war.forces(simulation)
    if not armies:
        return []
    world = _d(_sections.world_model_of(simulation))
    here = settlement_of(world, location) or location
    place = _s(_d(_d(world.get("locations")).get(here)).get("name")) or "this place"
    besieging = {_s(_d(siege).get("by")) for siege in S.part(simulation, S.SIEGES).values() if _s(_d(siege).get("place")) == here}
    strength: dict[tuple[str, bool], int] = {}
    for force_id, force in sorted(armies.items()):
        if _s(force.get("at")) == here:
            key = _s(force.get("polity")), force_id in besieging
            strength[key] = strength.get(key, 0) + war.BAND * int(force.get("strength") or 0)
    lines = []
    for (polity_id, outside), count in strength.items():
        whose = f"{count} soldiers of {_s(S.polity(simulation, polity_id).get('name')) or polity_id}"
        lines.append(f"{whose} besiege {place}: no one comes or goes by its roads unseen." if outside else
                     f"{whose} hold {place}, which they have taken." if occupier_of(simulation, here) == polity_id else
                     f"{whose} stand in {place}.")
    return lines


def _falls(simulation: Mapping[str, Any], siege: Mapping[str, Any], armies: Mapping[str, Any]) -> str:
    """When a district that is held, not starved, is the besieger's: what those it stands over can count."""
    if _s(_d(_d(armies.get(_s(siege.get("by")))).get("orders")).get("kind")) != "hold":
        return ""
    left = int(siege.get("since") or 0) + war.HOLD_DAYS - today(simulation)
    return f", and falls {'tonight' if left <= 0 else f'in {left + 1} days'} if nothing is done"


def _acts_open(simulation: Mapping[str, Any]) -> list[str]:
    """What the hero could do in the war where they stand: "What can I do about the siege?" was answered "Nothing's
    yours to do yet", with three acts open."""
    from app.apps.rpg.rules.politics import government

    present = {_s(npc) for npc in _d(_sections.present_npc_state_of(simulation)).get("present_npc_ids") or ()}
    words = [label[0].lower() + label[1:] for _, label, need in government.offers(simulation, present)
             if _s(need.get("kind")) in ("side", "siege", "tactic", "ambush", "promise")]
    return [f"You could {', '.join(words[:-1]) + ' or ' + words[-1] if len(words) > 1 else words[0]}."] if words else []


def marching(simulation: Mapping[str, Any], here: str, war_id: str = "") -> list[str]:
    """The forces on the road to ``here`` and when each arrives: an army a day off is no secret to the streets it is
    marching on (the playtest: a district was told no battle had been fought, and nothing of the army due next day)."""
    lines = []
    for _, force in sorted(war.forces(simulation).items()):
        if not here or _s(force.get("to")) != here or (war_id and _s(force.get("war")) != war_id):
            continue
        ahead = int(force.get("arrives") or 0) - today(simulation)
        when = "within the day" if ahead <= 0 else "tomorrow" if ahead == 1 else f"in {ahead} days"
        owner = _s(S.polity(simulation, _s(force.get("polity"))).get("name")) or _s(force.get("polity"))
        lines.append(f"A force of {owner}, {war.BAND * int(force.get('strength') or 0)} strong, is on the road here and arrives {when}.")
    return lines


def _mine(simulation: Mapping[str, Any]) -> list[str]:
    """The polities the hero has an office or shares in."""
    return [pid for pid, row in sorted(S.polities(simulation).items())
            if int(_d(_d(row).get("shares")).get(HERO) or 0)
            or any(_s(_d(office).get("holder")) == HERO for office in _d(_d(row).get("offices")).values())]


def _ways_in(simulation: Mapping[str, Any], sovereign: str) -> list[str]:
    """The open offices of the sovereign here, and of a polity whose ruler is present, with how each is come by."""
    from app.apps.rpg.rules.politics import government

    present = {_s(npc) for npc in _d(_sections.present_npc_state_of(simulation)).get("present_npc_ids") or ()}
    lines = []
    for pid, row in sorted(S.polities(simulation).items()):
        row = _d(row)
        offices = _d(row.get("offices"))
        chief = next((_d(item) for _, item in sorted(offices.items())
                      if _s(_d(item).get("kind")) in ("ruler", "chair") and _s(_d(item).get("holder"))), {})
        if pid != sovereign and S.acting(chief) not in present:
            continue
        name = _s(row.get("name")) or pid
        for office_id in succession.open_offices(simulation, pid):
            office = _d(offices.get(office_id))
            if _s(_d(_d(row.get("backed")).get(office_id)).get("candidate")) == HERO:
                continue  # told with the hero's own
            ways = []
            if _s(office.get("kind")) in ("officer", "seat") and chief:
                ways.append(f"its {_s(chief.get('title')) or 'ruler'} may give it to someone they trust")
            if pid == sovereign and _s(office.get("succession")) in ("chosen", "elected"):
                blocs = [_s(_d(_d(row.get("blocs")).get(bid)).get("name")) or bid
                         for bid, people in government.strong_blocs(simulation, pid) if people]
                known = "" if _s(office.get("kind")) not in government.HIGH else \
                    " and well thought of by " + the(name) + " itself"
                ways.append("anyone may stand for it here who is trusted by one of " + _and(blocs) + known if blocs else
                            "no faction in it is strong enough to back anyone for it")
            title = _s(office.get("title")) or office_id
            lines.append(f"The office of {title} in {name} stands open" + (": " + "; or ".join(ways) if ways else "") + ".")
        if corporate.is_corporate(row):
            lines.append(f"{name}'s board votes by its shares: whoever holds enough has a seat, and one who holds "
                         "shares may sell them.")
    return lines


def shares_told(simulation: Mapping[str, Any]) -> list[str]:
    """Whose shares are for sale here and for how much, and what the hero holds: asked their price to their face, a
    holder said only that shares are no question of price."""
    present = {_s(npc) for npc in _d(_sections.present_npc_state_of(simulation)).get("present_npc_ids") or ()}
    npcs = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    lines, held = [], []
    for pid, row in sorted(S.polities(simulation).items()):
        row, name = _d(row), _s(_d(row).get("name")) or pid
        if not corporate.is_corporate(row):
            continue
        voting = corporate.voting(row, pid)
        for npc in (npc for npc in voting if npc in present):
            cost = coins(corporate.asking(simulation, pid, npc) * voting[npc], simulation)
            lines.append(f"{_s(_d(npcs.get(npc)).get('name')) or npc} holds {voting[npc]} of {name}'s {sum(voting.values())} "
                         f"voting shares and would sell them for {cost}.")
        if HERO in voting:
            seats = corporate.seats(row, pid).get(HERO, 0)
            held.append(f"You hold {voting[HERO]} of {name}'s {sum(voting.values())} voting shares: "
                        f"{seats} of its board's {sum(corporate.seats(row, pid).values())} seats"
                        + (_before(simulation, pid, ", with a vote") if seats else "") + ".")
    return [*lines, *held] or ["No one here has shares to sell."]


__all__ = ["asked_of_rule", "asked_of_shares", "decision_words", "last_decision", "marching", "offices_read", "own_offices",
           "petition_elsewhere", "petition_told", "polity_named", "rule_told", "shares_told", "sittings_known", "sittings_told", "topic_of", "vote_asked", "war_told", "wars_told"]
