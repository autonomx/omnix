"""Names that open their lore (evolution roadmap EV-12).

Every mention of an entry with lore (a person, a place, a group, a creature, a thing, a quest) in a response can be
opened. The narrator and the dialogue call mark what they name, ``[[words|entry id]]``; the marks never reach the
text: each is taken out as it is written (``note``: drafts and the final text alike are plain), and kept only to say
which entry a name means where two share it. The links are worked out on the final, checked text (``spans``): every
name of an entry the hero may be shown, written as it is (a proper name: "Starfall Village", not "the village"), or as
a model's mark of one of that entry's names. An entry kept from the hero (a hidden place, a secret thing) is never
linked, nor an id the world does not have. Deterministic prose (the fallback, the journal, the quest log) is linked
the same way, from the names alone.

A link of an entry the hero did not know yet means they have heard of it now: a narration proposal (EV-11) the next
turn folds in (``rules/hero_knowledge.heard_of``). A click opens ``entry_view``: the entry's public lore, what the hero
has learned of it, and links onward; it is no turn, makes no model call, takes no lock and writes nothing.
"""
from __future__ import annotations

import re
from contextvars import ContextVar
from typing import Any, Collection, Iterable, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections, kinship, kinship as K
from app.apps.rpg.foundation.state.facts_book import facts_as_known
from app.apps.rpg.foundation.state.kin import conflicts
from app.apps.rpg.foundation.state.proposals import Proposal
from app.apps.rpg.rules.aspirations.back import since_you_met
from app.apps.rpg.rules.contracts import secrets_held
from app.apps.rpg.rules.dialogue.asks import person_name
from app.apps.rpg.rules.dialogue.names import knows_hero_name
from app.apps.rpg.rules.economy.dealings import dealings_with
from app.apps.rpg.rules.family.home import MILESTONE_WORDS
from app.apps.rpg.rules.hero_knowledge import world_entries
from app.apps.rpg.rules.intrigue.esteem import shown_to_hero
from app.apps.rpg.rules.intrigue.view import on_card
from app.apps.rpg.rules.party.romance import told
from app.apps.rpg.rules.secrets import for_the_model, outward
from app.apps.rpg.rules.social.view import who_they_know

MARK = re.compile(r"\[\[([^\[\]|]{1,120})\|([^\[\]|]{1,200})\]\]")
# What an outcome's line reports as someone's words (``reported_speaking``).
_SAYS = re.compile(r"\b(?:says|said|tells|asks|answers|replies|calls)\b")
# "The [[the Undertone|...]]": the article written before a mark whose words begin with one.
_ARTICLE_TWICE = re.compile(r"\b([Tt]he|[Aa]n?) \[\[(?:[Tt]he|[Aa]n?) ([^\[\]|]{1,120}\|)")
# "the Clean Licence Frame [[Clean Licence Frame|...]]": a name written, and then its mark.
_NAME_TWICE = re.compile(r"\b([^\[\]|\n]{2,80}?) \[\[(?=\1\|)")
# "Nell [[Nell Kessick|...]]": the first of a name's words written, and then the whole name's mark.
_FIRST_TWICE = re.compile(r"\b([A-Z][\w'\u2019-]+) \[\[(?=\1 [^\[\]|]+\|)")
# "It ends. [[the Dead Mile|...]] has been": a marked name's article that begins a sentence (not after an ellipsis).
_BEGINS = re.compile(r"(\A|\n\s*|(?<!\.\.)[.!?][\"”’']?\s+)\[\[(the|an?)\b")
_OPEN = re.compile(r"\[\[[^\]]*$")  # a mark the writer has begun and not closed yet (a draft)
_BROKEN = re.compile(r"\[\[([^\[\]|]{1,120})\|[^\s\]]*\]?\]?")  # a final text's mark never closed: its words kept
_NAME_KEYS = ("name", "title", "display_name")
_ALIAS_KEYS = ("aliases", "callings", "titles", "other_names")
_MIN_NAME = 3
_TITLES = frozenset({"captain", "lady", "lord", "master", "mistress", "sister", "brother", "father", "mother", "elder",
                     "king", "queen", "prince", "princess", "doctor", "sergeant", "commander", "archon", "warden",
                     "the", "of"})
_MARKS: ContextVar[tuple[tuple[str, str], ...]] = ContextVar("RPG_LORE_MARKS", default=())
# A quote inside narration, marked with its speaker (EV-13): ``<<speaker id|the quote>>``, spoken in their voice.
# Its quote holds a person's longest line (``turn/dialogue.MAX_LINE``, 800) with its quotation marks.
QUOTE = re.compile(r"<<([^<>|]{1,200})\|([^<>]{1,802})>>")
# A double-quoted part of a person's answer, quotation marks included: every one is theirs (scene-prose.md, 2).
_SPOKEN = re.compile('["“][^"“”]+["”]')
_OPEN_QUOTE = re.compile(r"<<[^>]*$")
# A quote mark with no words in it: its sentence was written round a quote that is not there.
EMPTY_QUOTE = re.compile(r"<<[^<>|]{1,200}\|[\s\"“”']*>>")
# A quote mark whose words were written with no quotation mark at all: shown, nobody could tell it is speech.
_UNQUOTED = re.compile(r"<<([^<>|]{1,200})\|(\s*)([^\s<>\"“”'‘][^<>\"“”]{0,798}?)(\s*)>>")
_QUOTES: ContextVar[tuple[tuple[str, str], ...]] = ContextVar("RPG_QUOTE_MARKS", default=())


def _once(text: Any) -> str:
    """A mark's words written once: not the name before its mark, nor an article before one that begins with it; its
    article a capital where it begins a sentence."""
    once = _FIRST_TWICE.sub("[[", _NAME_TWICE.sub("[[", _ARTICLE_TWICE.sub(r"[[\1 \2", _s(text))))
    return _BEGINS.sub(lambda match: f"{match.group(1)}[[{match.group(2).capitalize()}", once)


def quoted(text: Any) -> str:
    """``text`` with quotation marks round a marked quote written without any, so it is shown as speech."""
    return _UNQUOTED.sub(r'<<\1|\2"\3"\4>>', _s(text))


def strip_marks(text: str, *, draft: bool = False) -> str:
    """``text`` as it is shown: each mark's words, without the mark. In a ``draft``, a mark still being written is
    left out; in a final text, a mark never closed keeps its words, and a stray bracket is dropped."""
    plain = QUOTE.sub(lambda match: match.group(2), MARK.sub(lambda match: match.group(1), _once(quoted(text))))
    if draft:
        return _OPEN_QUOTE.sub("", _OPEN.sub("", plain))
    plain = _BROKEN.sub(lambda match: match.group(1), plain).replace("[[", "").replace("]]", "")
    return re.sub(r"<<[^<>|]{1,200}\|", "", plain).replace("<<", "").replace(">>", "")


def note(text: str) -> str:
    """Keep the marks a model wrote in ``text`` for this response's links, and return it without them."""
    text = _once(quoted(text))
    found = tuple((match.group(1).strip(), match.group(2).strip()) for match in MARK.finditer(_s(text)))
    if found:
        _MARKS.set((*_MARKS.get(), *found))
    quotes = tuple((match.group(1).strip(), strip_marks(match.group(2)).strip()) for match in QUOTE.finditer(_s(text)))
    if quotes:
        _QUOTES.set((*_QUOTES.get(), *quotes))
    return strip_marks(text)


def noted() -> tuple[tuple[str, str], ...]:
    """The marks noted in this context: (words, entry id)."""
    return _MARKS.get()


def taken() -> tuple[tuple[str, str], ...]:
    """The marks noted in this context, which are then forgotten: one response's marks never link the next's."""
    marks = _MARKS.get()
    _MARKS.set(())
    return marks


def taken_quotes() -> tuple[tuple[str, str], ...]:
    """The quote marks noted in this context, which are then forgotten: (speaker id, the quote)."""
    quotes = _QUOTES.get()
    _QUOTES.set(())
    return quotes


def reported_speaking(simulation: Mapping[str, Any], lines: Iterable[Any]) -> set[str]:
    """The party's members whom the turn's own outcome reports saying something ("Ysolde reads it twice. She says the
    rows will hear it"): their words are committed, so they may be quoted. A sentence is a member's when it opens with
    their name, or with a pronoun straight after one that is."""
    names = {_s(_d(row).get("npc_id")): (person_name(simulation, _s(_d(row).get("npc_id"))).split() or [""])[0]
             for row in _l(_d(_sections.party_state_of(_d(_sections.player_state_of(simulation)))).get("companions"))}
    speaking: set[str] = set()
    for line in lines:
        whose = ""
        for sentence in re.split(r"(?<=[.!?])\s+", _s(line)):
            first = (re.findall(r"[^\W\d_][\w'\u2019-]*", sentence) or [""])[0]
            if first not in ("She", "He", "They"):
                whose = next((npc_id for npc_id, name in names.items() if name and name == first), "")
            if whose and _SAYS.search(sentence):
                speaking.add(whose)
    return speaking


def quiet_members(simulation: Mapping[str, Any], lines: Iterable[Any] = ()) -> list[str]:
    """The party's members who may not be quoted this turn (party.md, 8): every one but the member whose reaction the
    turn committed, those in its family scene (family.md, 8: a wedding's couple and guests) and those whom its outcome's
    ``lines`` report speaking. They may still be described, by what the turn committed."""
    party = _d(_sections.party_state_of(_d(_sections.player_state_of(simulation))))
    reaction = _d(party.get("reaction"))
    # banter is a thread on the conversation channel (ambient-talk.md, 7; Q-439), not the scene: its two stay quiet
    speaking = set() if _s(reaction.get("with_id")) else {_s(reaction.get("npc_id"))}
    speaking |= {_s(person) for person in _l(_d(kinship.family_of(simulation).get("scene")).get("residents"))}
    speaking |= reported_speaking(simulation, lines)
    return sorted({_s(_d(row).get("npc_id")) for row in _l(party.get("companions"))} - speaking - {""})


def member_reaction(simulation: Mapping[str, Any]) -> dict[str, str]:
    """The member whose reaction the turn committed, for the narrator to phrase as their marked quote (party.md, 8):
    who, and whether they approve or object; never the leaning or the number behind it. Empty on a quiet turn."""
    party = _d(_sections.party_state_of(_d(_sections.player_state_of(simulation))))
    reaction = _d(party.get("reaction"))
    speaker = _s(reaction.get("npc_id"))
    if not speaker:
        return {}
    if _s(reaction.get("scene")):  # a romance scene with the hero (party.md, 10): the stage, never a number
        return {"speaker_id": speaker, "scene": _s(reaction.get("scene")), "about": _s(reaction.get("about"))}
    if _s(reaction.get("with_id")):  # banter: a thread on the conversation channel (Q-439), not the narrator's
        return {}
    if _s(reaction.get("about")):  # an interjection: what gives them cause, never the trigger's rule
        return {"speaker_id": speaker, "about": _s(reaction.get("about"))}
    return {"speaker_id": speaker, "reaction": "approves" if reaction.get("approves") else "objects"}


def family_scene(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The turn's family scene (family.md, section 8) for the narrator: its kind, who is there, the milestones it may
    tell and what it is about; never a number or a wish. Empty on a turn without one."""
    scene = _d(kinship.family_of(simulation).get("scene"))
    if not scene:
        return {}
    people = kinship.people(simulation)

    def name(person: str) -> str:
        return _s(_d(people.get(person)).get("name")) or person

    return {"kind": _s(scene.get("kind")), "speaker_ids": [_s(person) for person in _l(scene.get("residents"))
                                                         if _s(person)],
            "children": [{"name": name(_s(child)), "stage": kinship.stage_of(simulation, _s(child))}
                         for child in _l(scene.get("children"))],
            "milestones": [f"{name(_s(_d(row).get('child')))} {MILESTONE_WORDS.get(_s(_d(row).get('kind')), '')}"
                           for row in _l(scene.get("milestones"))],
            "about": _s(scene.get("about"))}


def member_romances(simulation: Mapping[str, Any]) -> list[dict[str, str]]:
    """Where each member's romance with the hero stands, in words (party.md, 10), for the narrator: no number, and no
    stage, vow or break beyond it."""
    party = _d(_sections.party_state_of(_d(_sections.player_state_of(simulation))))
    rows = [(_s(_d(row).get("npc_id")), told(simulation, _s(_d(row).get("npc_id")))) for row in _l(party.get("companions"))]
    return [{"npc_id": npc_id, "between_them": words} for npc_id, words in rows if npc_id and words]


def quote_speakers(simulation: Mapping[str, Any], lines: Iterable[Any] = ()) -> list[str]:
    """Who may be quoted in the narration: those in the scene, those the hero has spoken with and the family scene's
    people, but the party's quiet members; a quote marked to anyone else is read in the narrator's voice."""
    present = _l(_d(_sections.present_npc_state_of(simulation)).get("present_npc_ids"))
    spoken = _d(_d(simulation.get("dialogue")).get("exchanges"))

    family = _l(_d(kinship.family_of(simulation).get("scene")).get("residents"))  # the family scene's (family.md, 8)
    return sorted({str(npc_id) for npc_id in [*present, *spoken, *family] if npc_id}
                  - set(quiet_members(simulation, lines)))


def voices(text: str, simulation: Mapping[str, Any], quotes: Iterable[tuple[str, str]]) -> list[dict[str, Any]]:
    """Where a quote inside ``text`` is spoken in its speaker's voice (EV-13): ``{"speaker_id", "start", "end"}``,
    kept only for someone who is in the scene or has spoken before; the rest is the narrator's."""
    here = quote_speakers(simulation)
    found: list[dict[str, Any]] = []
    at = 0
    for speaker, quote in quotes:
        if speaker not in here or not quote:
            continue
        start = text.find(quote, at)
        if start < 0:
            continue
        found.append({"speaker_id": speaker, "start": start, "end": start + len(quote)})
        at = start + len(quote)
    return found


def spoken_spans(scene: str, speaker_id: str) -> list[dict[str, Any]]:
    """Where each quoted part of a person's answer is in ``scene``, all theirs (scene-prose.md, 2): the code's
    marking, never the model's. Python string indices (code points), as ``voices`` counts them."""
    if not speaker_id:
        return []
    return [{"speaker_id": speaker_id, "start": match.start(), "end": match.end()} for match in _SPOKEN.finditer(scene)]


def _names(row: Mapping[str, Any], family: str = "") -> list[str]:
    """An entry's names: its name, title and aliases; and a person's own names in it ("Rhea" of "Captain Rhea
    Sunward"), which link only where no other entry shares them."""
    names = [_s(row.get(key)) for key in _NAME_KEYS]
    for key in _ALIAS_KEYS:
        names += [_s(alias) for alias in _l(row.get(key))]
    if family == "person":
        names += [word for word in _s(row.get("name")).split()[:3]
                  if len(word) >= 4 and word[:1].isupper() and word.casefold() not in _TITLES]
    return [name.strip() for name in dict.fromkeys(names) if len(name.strip()) >= _MIN_NAME]


def linkable(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """The entries a response may link, by id: their family and names. None kept from the hero."""
    rows = world_entries(simulation)
    holders: dict[str, set[str]] = {}  # each word of every entry's name, and the entries whose name holds it
    for entry_id, row in rows.items():
        for word in _s(row.get("name")).split():
            holders.setdefault(word, set()).add(entry_id)
    found: dict[str, dict[str, Any]] = {}
    for entry_id, row in rows.items():
        whole = _names(row)
        if row.get("hidden") is True or row.get("secret") is True or not whole:
            continue
        # A person's own name ("Elyra" of "Elyra Moonroot") links them only when no other entry's name holds it,
        # one kept from the hero included ("Moonroot" of the Moonroot Ruins).
        parts = [name for name in _names(row, row["family"]) if name not in whole
                 and holders.get(name, set()) <= {entry_id}]
        found[entry_id] = {"family": row["family"], "names": [*whole, *parts]}
    return found


def spans(text: str, simulation: Mapping[str, Any], *, marks: Iterable[tuple[str, str]] = (),
          entries: Mapping[str, Mapping[str, Any]] | None = None) -> list[dict[str, Any]]:
    """The links of ``text`` (final and plain): ``{"entry_id", "start", "end"}``, in order, none overlapping. A name
    as it is written links its entry; one two entries share links the one a mark names, else neither; a mark links
    its words as the writer wrote them (in whatever case), when they are one of its entry's names."""
    entries = linkable(simulation) if entries is None else entries
    marked: dict[str, set[str]] = {}
    for words, entry_id in marks:
        if entry_id in entries and words.casefold() in {name.casefold() for name in entries[entry_id]["names"]}:
            marked.setdefault(words, set()).add(entry_id)
    by_name: dict[str, set[str]] = {}
    for entry_id, row in entries.items():
        for name in row["names"]:
            if name[:1].isupper():
                by_name.setdefault(name, set()).add(entry_id)
    found: list[tuple[int, int, str]] = []
    taken: list[tuple[int, int]] = []

    def free(start: int, end: int) -> bool:
        return all(end <= left or start >= right for left, right in taken)

    for name in sorted({*by_name, *marked}, key=len, reverse=True):
        ids = marked.get(name) or by_name.get(name, set())  # the writer's mark settles a name two entries share
        for match in re.finditer(rf"(?<![\w']){re.escape(name)}(?![\w'])", text):
            if len(ids) != 1 or not free(match.start(), match.end()):
                continue
            taken.append((match.start(), match.end()))
            found.append((match.start(), match.end(), next(iter(ids))))
    return [{"entry_id": entry_id, "start": start, "end": end} for start, end, entry_id in sorted(found)]


def visible_links(visible: Mapping[str, Any], simulation: Mapping[str, Any],
                  marks: Iterable[tuple[str, str]] = ()) -> dict[str, Any]:
    """The links of a turn's visible response: its narration's, and each message's."""
    entries = linkable(simulation)
    marks = tuple(marks)
    return {"narration": spans(_s(visible.get("narration")), simulation, marks=marks, entries=entries),
            "messages": [spans(_s(_d(message).get("text")), simulation, marks=marks, entries=entries)
                         for message in _l(visible.get("messages"))]}


def _only(links: Mapping[str, Any], allowed: Collection[str] | None, never: Collection[str] = ()) -> dict[str, Any]:
    def kept(row: Any) -> list[dict[str, Any]]:
        return [span for span in _l(row) if (allowed is None or span["entry_id"] in allowed) and span["entry_id"] not in never]

    return {"narration": kept(links.get("narration")), "messages": [kept(row) for row in _l(links.get("messages"))]}


def linked_entries(links: Mapping[str, Any]) -> list[str]:
    """The entries a response's links name, in order, each once."""
    named = [_s(_d(span).get("entry_id")) for span in _l(links.get("narration"))]
    named += [_s(_d(span).get("entry_id")) for row in _l(links.get("messages")) for span in _l(row)]
    return [entry_id for entry_id in dict.fromkeys(named) if entry_id]


def links_to(entry_ids: Iterable[str]) -> dict[str, Any]:
    """Links naming ``entry_ids`` wherever they stand: what a response's kept set is proposed from."""
    return {"narration": [{"entry_id": entry_id} for entry_id in entry_ids], "messages": []}


def with_links(visible: Mapping[str, Any], document: Mapping[str, Any] | None, *,
               only: Collection[str] | None = None, never: Collection[str] = ()) -> dict[str, Any]:
    """``visible`` with its links (``links``), worked out on its final text against the campaign ``document``. ``only``:
    the entries it may link, for another take of a turn; any other it names stays plain text, as do those in ``never``
    (names that are only small talk's, npc-chatter.md, 6)."""
    if not isinstance(document, Mapping):
        return dict(visible)
    simulation = _d(_sections.simulation_state_of(document))
    # Spans the turn already holds (a person's answer, marked by the code, and the writer's marks placed where each
    # was written; scene-prose.md, 2) are its quotes. Only a response holding none has its noted marks found by their
    # words, which could pick the same words said earlier (by the hero, say). The marks are taken either way, so one
    # response's never reach the next.
    held = [dict(span) for span in _l(_d(visible.get("voices")).get("narration")) if isinstance(span, Mapping)]
    noted = taken_quotes()
    found = [] if held else voices(_s(visible.get("narration")), simulation, noted)
    merged = {(span.get("start"), span.get("end")): span for span in [*held, *found]}
    links = visible_links(visible, simulation, taken())
    return {**dict(visible), "links": _only(links, only, never),
            "voices": {"narration": sorted(merged.values(), key=lambda span: int(span.get("start") or 0))}}


def heard_of_now(links: Mapping[str, Any], simulation: Mapping[str, Any]) -> list[str]:
    """The entries the links name that the hero did not know: they have heard of them now."""
    from app.apps.rpg.rules.hero_knowledge import known_entries

    known = known_entries(simulation)
    return [entry_id for entry_id in linked_entries(links) if entry_id not in known]


def propose_heard_of(session_id: str, document: Mapping[str, Any] | None, links: Mapping[str, Any], *,
                     revision: int) -> int:
    """The hero's having heard of what the response named, as narration proposals for the next turn (EV-11)."""
    from app.apps.rpg.foundation.persistence.rpg_proposal_repository import record_proposals

    if not isinstance(document, Mapping):
        return 0
    heard = heard_of_now(links, _d(_sections.simulation_state_of(document)))
    proposals = [Proposal(proposal_id=f"heard:{session_id}:{revision}:{entry_id}", kind="heard_of", source="narration",
                          after_revision=revision, reason="the response named it", payload={"entry_id": entry_id})
                 for entry_id in heard]
    return record_proposals(session_id, proposals) if proposals else 0


_LORE_KEYS = {"person": ("role", "description", "appearance", "background"),
              "place": ("description", "region_name", "kind"), "group": ("description", "kind"),
              "quest": ("objective", "description"), "item": ("description", "type", "rarity"),
              "creature": ("description", "threat", "habitat")}


def entry_view(document: Mapping[str, Any], entry_id: str) -> dict[str, Any] | None:
    """What a click on a link opens: the entry's public lore (no secret field, no sentence telling a secret), what
    the hero has learned of it (how they know it, what people told them, the facts they learned that name it), and
    links onward from its lore. ``None`` for an entry the hero may not be shown. Reads only."""
    from app.apps.rpg.rules.hero_knowledge import known_entries

    simulation = _d(_sections.simulation_state_of(document))
    entries = linkable(simulation)
    if entry_id not in entries:
        return None
    row = world_entries(simulation)[entry_id]
    family = entries[entry_id]["family"]
    secrets = list(secrets_held(_d(_sections.world_model_of(simulation)).get("npcs")))
    lore = for_the_model({key: row.get(key) for key in _LORE_KEYS.get(family, ("description",))
                          if isinstance(row.get(key), str) and _s(row.get(key))}, secrets)
    if family == "person":  # what they show, not what their description says they keep to themselves
        shown = {key: outward(text) if key in ("description", "background") else text for key, text in lore.items()}
        lore = {key: text for key, text in shown.items() if text}
    told = [_s(fact.get("text")) for npc_id, fact_ids in _d(_d(simulation.get("dialogue")).get("known_facts")).items()
            for fact in _knowledge_rows(simulation, str(npc_id)) if _s(fact.get("fact_id")) in set(_l(fact_ids))
            and _mentions(_s(fact.get("text")), entries[entry_id]["names"])]
    facts = [fact["told"] for fact in facts_as_known(_sections.world_facts_of(simulation)).values()
             if _mentions(fact["told"], entries[entry_id]["names"])]
    learned = {"known_as": known_entries(simulation).get(entry_id, ""),
               "told": for_the_model(told, secrets), "facts": for_the_model(facts, secrets)}
    text = " ".join(_s(value) for value in lore.values())
    onward = [span for span in spans(text, simulation, entries=entries) if span["entry_id"] != entry_id]
    view = {"entry_id": entry_id, "family": family, "name": entries[entry_id]["names"][0], "lore": lore,
            "learned": learned, "links": {"lore": onward, "text": text}}
    if family == "person":
        view["with_you"] = _with_you(simulation, entry_id, secrets)

        met = since_you_met(simulation, entry_id)
        if met:
            view["since_you_met"] = met
        knows = who_they_know(simulation, entry_id)
        if knows:
            view["who_they_know"] = [{"name": row["name"], "how": row["how"], "known": row["known"]} for row in knows]
    return view


def _with_you(simulation: Mapping[str, Any], npc_id: str, secrets: list[str]) -> dict[str, Any]:
    """A person and the hero, as the hero could tell it: how they take the hero, whether they know the hero's name
    (Q-128), what they remember of the hero (Q-75), the hero's trades with them, what they sell, and the quests they
    gave. Never their trust as a number, a secret, or a quest the log does not hold."""
    from app.apps.rpg.rules.economy.trade import stock_left

    regard, memories = shown_to_hero(simulation, npc_id)  # as the hero could know it, whatever a guise has done

    remembers = [{"day": int(row.get("day") or 1), "text": _s(row.get("text")),
                  **({"promise": _s(row.get("status")) or "open"} if row.get("kind") == "promised" else {})}
                 for _, row in sorted(enumerate(memories), reverse=True,
                                      key=lambda item: (int(item[1].get("day") or 1), item[0])) if _s(row.get("text"))]
    dealings = [re.sub(r"^the hero ", "You ", line) for line in dealings_with(simulation, npc_id)]
    world = _d(_sections.world_model_of(simulation))
    sells = [_s(_d(offer).get("label")) for offer in _l(_d(world.get("offers")).get(npc_id))
             if _s(_d(offer).get("label")) and stock_left(simulation, _d(offer)) != 0]
    quests = [{"title": _s(quest.get("title")), "status": _s(quest.get("status"))}
              for quest in (_d(row) for row in _l(_d(_sections.quest_state_of(simulation)).get("quests")))
              if npc_id in {_s(quest.get("giver_id")), _s(quest.get("offered_by"))} and _s(quest.get("title"))
              and _s(quest.get("status")) != "held"]
    return {"regard": regard, "knows_your_name": knows_hero_name(simulation, npc_id),
            "remembers": [{**row, "text": for_the_model(row["text"], secrets)} for row in remembers],
            "dealings": for_the_model(dealings, secrets), "sells": list(dict.fromkeys(sells)), "quests": quests,
            **_kin_lines(simulation, npc_id), **on_card(simulation, npc_id)}


def _kin_lines(simulation: Mapping[str, Any], npc_id: str) -> dict[str, Any]:
    """A person's close kin the hero has met, as words ("Aric, their sibling"), and how they and the hero are bound
    (family.md, section 12): never a number or a wish not shown in play."""
    known = _d(simulation.get("relationship_state"))
    people = K.people(simulation)
    kin = [f"{_s(_d(people.get(other)).get('name'))}, their {word}" for other, word in sorted(
        K.close_kin(simulation, npc_id).items()) if other != K.HERO and other in known
        and _s(_d(people.get(other)).get("name"))]
    state = _s(K.partner_tie(simulation, K.HERO, npc_id).get("state"))
    bound = {"wed": "your spouse", "couple": "your partner",
             "separated": "separated from you: still married by their custom; neither may marry again"}.get(state, "")
    word = K.close_kin(simulation, K.HERO).get(npc_id, "")
    bound = bound or (f"your {word}" if word and word != "partner" else "")
    if npc_id in conflicts(simulation):
        bound = "bound to you by a vow while another binds you too; one must end"
    grief = K.grief_of(simulation, npc_id)
    return {**({"kin": kin} if kin else {}), **({"family": bound} if bound else {}),
            **({"grieving": True} if grief else {})}


def _knowledge_rows(simulation: Mapping[str, Any], npc_id: str) -> list[dict[str, Any]]:
    for entry in _l(_d(_sections.world_model_of(simulation)).get("knowledge")):
        if _s(_d(entry).get("npc_id")) == npc_id:
            return [_d(fact) for fact in _l(_d(entry).get("facts"))]
    return []


def _mentions(text: str, names: Iterable[str]) -> bool:
    return any(re.search(rf"(?<![\w']){re.escape(name)}(?![\w'])", text, re.IGNORECASE) for name in names)


__all__ = ["MARK", "QUOTE", "family_scene", "member_reaction", "member_romances", "quiet_members", "quote_speakers", "quoted", "spoken_spans", "taken_quotes", "voices", "entry_view", "heard_of_now", "linkable", "linked_entries", "links_to", "note", "noted", "propose_heard_of", "spans",
           "strip_marks", "taken", "visible_links", "with_links"]
