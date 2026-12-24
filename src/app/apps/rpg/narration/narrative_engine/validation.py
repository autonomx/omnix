"""Fail-closed validation, bounded repair, and deterministic fallback."""
from __future__ import annotations

import logging
import re
from contextlib import nullcontext
from dataclasses import dataclass, replace
from typing import Any, Mapping, Sequence

from app.caching.bounded_cache import bounded_lru_cache
from app.apps.rpg.foundation.model_records import attach_outcome, model_call
from app.apps.rpg.rules.interactions import gear as _gear

from .authority import BeatKind
from .claims import infer_claims, validate_claims
from .contracts import (
    EvidenceRecord,
    NarrativeBlock,
    TurnPresentationRequest,
    ValidationIssue,
    ValidationReport,
)
from .planner import NarrativePlan
from .writer import DeterministicNarrativeWriter, NarrativeWriter, WriterResult, writer_payload

logger = logging.getLogger(__name__)
# When a turn requires model-written prose and the model fails at runtime (an error,
# or prose that fails validation after repair), the turn publishes validated
# deterministic prose marked with this flag instead of failing after its state
# is committed. A writer that is not a live provider at all is still refused.
PROVIDER_REQUIRED_FALLBACK = "provider_required_fallback"

_TRUNCATION_MARKERS = ("...[truncated]", "[truncated]", "<truncated>")
_LABEL_PREFIX = re.compile(r"^(?:narrator|action|npc|result|reward)\s*:\s*", re.IGNORECASE)
_WHITESPACE = re.compile(r"\s+")
_REPAIRABLE_PROVIDER_CLAIM_ISSUES = {
    "claim_unplanned_evidence",
    "claim_scope_mismatch",
    "claim_authority_unsupported",
    "unsupported_claim_text",
}


def _scripts(text: str) -> set[str]:
    found: set[str] = set()
    for char in text:
        code = ord(char)
        if "A" <= char <= "Z" or "a" <= char <= "z":
            found.add("latin")
        elif 0x0400 <= code <= 0x04FF:
            found.add("cyrillic")
        elif 0x0600 <= code <= 0x06FF:
            found.add("arabic")
        elif 0xAC00 <= code <= 0xD7AF:
            found.add("hangul")
        elif 0x4E00 <= code <= 0x9FFF:
            found.add("han")
    return found


def _allowed_claim_refs(request: TurnPresentationRequest) -> set[str]:
    raw = request.authoritative_outcome.get("allowed_claim_refs") or request.metadata.get("allowed_claim_refs") or ()
    return {str(value) for value in raw if str(value).strip()}


# What the rules decide (RQ-3.3): an amount of coin, experience or health, a level, a thing gained or lost by name.
# The prose may say these only as the turn's evidence (its outcome, the scene) has them.
_AMOUNT = re.compile(r"\b(\d[\d,]*)\s+(gold|silver|copper|coins?|experience|xp|health|hit points|hp)\b", re.IGNORECASE)


@bounded_lru_cache(max_entries=32, ttl_seconds=3600.0)
def _amount_with(coin_words: tuple[str, ...]) -> re.Pattern[str]:
    """The amount pattern with a world's own coin words beside the usual ones (world-economy.md, 3)."""
    if not coin_words:
        return _AMOUNT
    extra = "|".join(re.escape(word) for word in sorted(coin_words, key=lambda word: (-len(word), word)))
    return re.compile(rf"\b(\d[\d,]*)\s+({extra}|gold|silver|copper|coins?|experience|xp|health|hit points|hp)\b",
                      re.IGNORECASE)
_LEVEL = re.compile(r"\blevel\s+(\d+)\b", re.IGNORECASE)
_GAINED = re.compile(r"\b(?:receive|receives|received|gain|gains|gained|earn|earns|earned|obtain|obtained|acquire|"
                     r"acquired|are given|is given|were given|are handed|loot|looted|lose|loses|lost)\b")
# A thing named in a sentence that tells of a gain or loss: "a Crown of Kings", "the Wayfarer Sigil".
_NAMED = re.compile(r"(?:\b(?:a|an|the|your|his|her|their)\s+|,\s*)((?:[A-Z][\w'-]+)(?:\s+(?:of|the|[A-Z][\w'-]+))*)")
_SENTENCE = re.compile(r"(?<=[.!?])\s+")
# A fight's lines give the hero's health as "hits you for 2 (98 of 100 left)": the blow, what is left, and the most
# there is. Only a line that hits the hero says the hero's health ("you hit the wolf for 4 (6 of 10 left)" is the wolf's).
_HEALTH_UNITS = frozenset({"health", "hit points", "hp"})
_HEALTH_FORMS = (r"\byou for {n} \(", r"\byou for \d+ \({n} of \d+ left\)", r"\byou for \d+ \(\d+ of {n} left\)")
# A foe's health, said in a sentence that does not speak of the hero's own: any blow's numbers (the playtest: "the
# wolf, down to 4 of its 10 health" sent the writer back, every other round, to write the turn again).
_ANY_HEALTH_FORMS = (r"(?<!\byou )\bfor {n} \(", r"(?<!\byou )\bfor \d+ \({n} of \d+ left\)",
                     r"(?<!\byou )\bfor \d+ \(\d+ of {n} left\)")  # a blow that hit someone not the hero
_HEROS_HEALTH = re.compile(r"\byou\b|\byou're\b|\byour (?:health|wounds?|life|strength|body|veins|chest|blood)\b",
                           re.IGNORECASE)


_CLAUSE = re.compile(r"[,;:]\s+|\s+(?:and|but|while)\s+")
_FOE_WORDS = re.compile(r"\b(?:it|its|itself|they|them|their|him|his|her|hers)\b", re.IGNORECASE)
_HEROS = re.compile(r"\byou\b|\byou're\b|\byour\b", re.IGNORECASE)  # the hero, in the sentence: "your arm bleeds"


# Who the turn's blows struck, as its fight lines name them ("you hit the echo wolf for 4 (5 of 10 left)").
_STRUCK = re.compile(r"\bhits? (the )?([a-z0-9][a-z0-9' -]*?) for \d+")


def _struck(evidence_text: str) -> set[str]:
    """What the turn's blows struck, as a clause may name it after "the". A creature (its line says "the"): the whole
    name or a part ending in its last word ("the echo wolf", "the wolf"; never "the echo", which a scene says of
    anything: the twelfth review). A person (named bare, "you hit Captain Rhea Sunward"): any word of the name, a
    title too ("the captain": the thirteenth). The hero aside."""
    names: set[str] = set()
    for article, name in _STRUCK.findall(evidence_text):
        words = name.split()
        if not words or name == "you":
            continue
        if article:
            names.update(" ".join(words[start:]) for start in range(len(words)))
        else:
            names.update(word for word in words if len(word) > 2)
    return names


def _of_a_foe(clause: str, sentence: str, evidence_text: str = "") -> bool:
    """Whether a clause speaks of a foe's health: it names no "you", and its sentence names none or the clause points
    at someone else, by a pronoun or by a foe the turn's blows struck ("you hit the wolf, leaving it at 5 health",
    "your blade bites, and the wolf staggers at 5 health" where the echo wolf was hit; not "bleeding, down to 5
    health, you press on", nor "the night closing in at 5 health" because the scene names a night)."""
    if _HEROS_HEALTH.search(clause):
        return False
    if not _HEROS.search(sentence) or _FOE_WORDS.search(clause) is not None:
        return True
    lowered = clause.casefold()
    return any(re.search(r"\bthe " + re.escape(tail) + r"\b", lowered) for tail in _struck(evidence_text))


def _unsupported_amounts(clause: str, evidence_text: str, *, foes: bool,
                         coin_words: tuple[str, ...] = ()) -> list[str]:
    said = []
    forms = _ANY_HEALTH_FORMS if foes else _HEALTH_FORMS
    for number, unit in _amount_with(coin_words).findall(clause):
        amount = number.replace(",", "")
        if re.search(rf"\b{re.escape(amount)}\s+{re.escape(unit.casefold().rstrip('s'))}", evidence_text):
            continue
        if unit.casefold() in _HEALTH_UNITS and any(
            re.search(form.format(n=re.escape(amount)), evidence_text) for form in forms
        ):
            continue
        said.append(f"{number} {unit}")
    return said


# A rarity or property said of a piece of gear (gear-and-items.md section 9, Q-14: by subject): "your legendary knife",
# "a keen blade". An item's facts come in brackets, its rarity and kind first ("Iron Knife (rare knife; keen: accuracy
# +1)"): in the turn's lines when it loots, buys or puts on a piece, and for what the hero wears on every turn (the
# request's ``gear_facts``). A claim is checked when the facts speak of that kind, and holds when they give that word
# to that kind; the captain's rare sword, when nothing the hero has or gained is a blade, is the world's colour.
_GEAR_CLAIMS = frozenset({"uncommon", "rare", "epic", "legendary", "keen", "swift", "warding", "quiet"})
_RARITY_FACT = re.compile(r"^(common|uncommon|rare|epic|legendary) ([a-z][a-z ]*)$")
# Words of a kind that name other things as often ("a rare band of travellers", "a plate of stew") are not read.
_NOT_GEAR = frozenset({"band", "charm", "scale", "plate", "mail", "cap", "coat", "staff", "club", "hood", "vest",
                       "jacket", "baton", "sling", "lance", "signet", "leather", "leathers", "padded"})
_GEAR_NOUNS = {word: kind.name for kind in _gear.KINDS.values()
               if kind.family in {_gear.WEAPON, _gear.BODY, _gear.SHIELD, _gear.HELM, _gear.CLOAK, _gear.JEWEL}
               for word in kind.words if " " not in word and word not in _NOT_GEAR}
_WORDS = re.compile(r"[a-z][a-z'-]*")
# A claim qualifies the noun in its own phrase: punctuation between them ("you stay quiet, dagger drawn") or a word
# that starts another phrase ("a rare sight for your sword") ends it.
_PHRASE_BREAK = re.compile(r"[,;:.!?()\[\]\"\u2014\u2013]|\s-\s")
# A gear word before one of these names a deed, not the piece: "a swift dagger strike", "a quiet blade stroke".
_DEEDS = frozenset({"strike", "strikes", "thrust", "thrusts", "stroke", "strokes", "blow", "blows", "cut", "cuts",
                    "slash", "slashes", "swing", "swings", "attack", "attacks", "work", "play", "fighter", "fighting"})
_BETWEEN = frozenset({"a", "an", "the", "your", "his", "her", "their", "its", "my", "of", "and", "but", "or", "is",
                      "was", "are", "were", "to", "in", "on", "at", "with", "from", "for", "as", "you", "it"})


def _gear_facts(evidence_text: str) -> set[tuple[str, str]]:
    """The (word, kind) pairs the item facts in ``evidence_text`` hold: each fact's rarity and each property."""
    held: set[tuple[str, str]] = set()
    for group in re.findall(r"\(([^()]*)\)", evidence_text):
        segments = [segment.strip() for segment in group.split(";")]
        kind = next((found.groups() for found in map(_RARITY_FACT.match, segments) if found), None)
        if kind is None:
            continue
        rarity, kind_name = kind[0], kind[1].strip().replace(" ", "_")
        held.add((rarity, kind_name))
        held.update((segment.partition(":")[0].strip(), kind_name) for segment in segments)
    return held


def _unsupported_gear(text: str, line_facts: str, worn_facts: str = "") -> list[str]:
    """Gear claims the facts do not hold. What the hero wears answers only for the hero's own ("your keen knife"); a
    piece the turn's lines speak of answers for any phrase of its kind ("the legendary knife you took")."""
    said: list[str] = []
    held = _gear_facts(line_facts) | _gear_facts(worn_facts)
    gained = {kind for _, kind in _gear_facts(line_facts)}
    worn = {kind for _, kind in _gear_facts(worn_facts)}
    for phrase in _PHRASE_BREAK.split(text.casefold()):
        words = [word.removesuffix("'s").removesuffix("\u2019s") for word in _WORDS.findall(phrase)]
        for index, word in enumerate(words):
            if word not in _GEAR_CLAIMS:
                continue
            noun, at = "", 0
            for at, later in enumerate(words[index + 1:index + 4], start=index + 1):  # "a rare steel sword"
                if later in _GEAR_NOUNS:
                    noun = later
                    break
                if later in _BETWEEN:
                    break
            if not noun or (at + 1 < len(words) and words[at + 1] in _DEEDS):  # "a swift dagger strike"
                continue
            kind = _GEAR_NOUNS[noun]
            yours = "your" in words[max(0, index - 3):index]
            if (kind in gained or yours and kind in worn) and (word, kind) not in held:
                said.append(f"{word} {noun}")
    return said


def _unsupported_material(text: str, evidence_text: str, coin_words: tuple[str, ...] = (), *,
                          gear_facts: Sequence[str] = ()) -> list[str]:
    """The rules' facts the prose states and the evidence does not hold; ``gear_facts``, what the hero wears."""
    said: list[str] = _unsupported_gear(
        text, evidence_text, " ".join(f"({' '.join(str(fact).casefold().split())})" for fact in gear_facts))
    for sentence in _SENTENCE.split(text):
        for clause in _CLAUSE.split(sentence):
            said += _unsupported_amounts(clause, evidence_text, foes=_of_a_foe(clause, sentence, evidence_text),
                                         coin_words=coin_words)
    for level in _LEVEL.findall(text):
        if not re.search(rf"\blevel\s+{level}\b", evidence_text):
            said.append(f"level {level}")
    for sentence in _SENTENCE.split(text):
        if not _GAINED.search(sentence):
            continue
        for name in _NAMED.findall(sentence):
            name = name.strip()
            if name and name.casefold() not in evidence_text:
                said.append(name)
    return said


def _word_count(blocks: Sequence[NarrativeBlock]) -> int:
    return sum(len(block.text.split()) for block in blocks)


def _said_the_hidden_name(request: TurnPresentationRequest, block: NarrativeBlock) -> bool:
    """Whether somebody who takes the hero for another says the hero's own name in a quote marked theirs, or in a line
    of theirs (stealth-and-intrigue.md, 18)."""
    guise = request.metadata.get("hero_guise")
    if not isinstance(guise, Mapping) or not guise.get("hero"):
        return False
    from app.apps.rpg.rules.dialogue.names import names_the_hero

    fooled = {str(row.get("npc_id") or "") for row in guise.get("taken_in") or () if isinstance(row, Mapping)}
    said = [block.text[int(quote["start"]):int(quote["end"])] for quote in block.metadata.get("quotes") or ()
            if isinstance(quote, Mapping) and str(quote.get("speaker_id") or "") in fooled]
    if block.kind is BeatKind.DIALOGUE and block.speaker_id in fooled:
        said.append(block.text)
    return any(names_the_hero(words, str(guise["hero"])) for words in said)


TOO_LONG = "word_budget_exceeded"
# The writer is asked for the budget; a little over it is no fault worth writing the scene again for.
_LENGTH_SLACK = 1.25


class NarrativeValidator:
    """Validate structure, evidence, knowledge, claims, agency, and output quality."""

    def validate(
        self,
        request: TurnPresentationRequest,
        plan: NarrativePlan,
        evidence: Sequence[EvidenceRecord],
        blocks: Sequence[NarrativeBlock],
    ) -> ValidationReport:
        issues: list[ValidationIssue] = []
        expected = {beat.beat_id: beat for beat in plan.beats}
        evidence_ids = {record.evidence_id for record in evidence}
        allowed_claims = _allowed_claim_refs(request)
        valid_speakers = set(request.actor_ids)
        if request.target_actor_id:
            valid_speakers.add(request.target_actor_id)
        seen_beats: set[str] = set()
        seen_text: set[str] = set()
        quote_speakers = {ref for record in evidence for ref in record.entity_refs} | {
            str(value) for value in request.metadata.get("quote_speakers") or ()}
        # The party's members who did not react this turn, whoever is asleep and whoever noticed nothing of what the
        # hero did: never quoted, though they may be described (party.md, 8; conduct-and-character.md, step 1b).
        quiet = {str(value) for value in request.metadata.get("quiet_members") or ()}

        for block in blocks:
            beat = expected.get(block.beat_id)
            if beat is None:
                issues.append(ValidationIssue("unplanned_block", "Block does not map to an approved beat.", block.block_id))
                continue
            if block.beat_id in seen_beats:
                issues.append(ValidationIssue("duplicate_beat", "A planned beat was written more than once.", block.block_id))
            seen_beats.add(block.beat_id)
            if block.sequence != beat.sequence or block.kind is not beat.kind or block.purpose is not beat.purpose:
                issues.append(ValidationIssue("beat_contract_changed", "Block changed the approved beat contract.", block.block_id))
            if block.speaker_id != beat.speaker_id:
                issues.append(ValidationIssue("speaker_changed", "Block changed the approved speaker.", block.block_id))
            if block.kind is BeatKind.DIALOGUE and (not block.speaker_id or block.speaker_id not in valid_speakers):
                issues.append(ValidationIssue("invalid_speaker", "Dialogue speaker is not present or permitted.", block.block_id))
            # A quote the writer marked inside a block is said by someone this turn's evidence places here
            # (scene-prose.md, 2): never anyone else.
            quoted = {str(quote.get("speaker_id") or "") for quote in block.metadata.get("quotes") or ()
                      if isinstance(quote, Mapping)}
            if quoted - valid_speakers - quote_speakers:
                issues.append(ValidationIssue("invalid_quote_speaker", "A quote is marked to someone not in the scene.", block.block_id))
            if quoted & quiet:
                issues.append(ValidationIssue("quiet_member_quoted", "Someone who says nothing this turn (a companion who did "
                                              "not react, someone asleep, someone who noticed nothing) is quoted; "
                                              "describe them instead.", block.block_id))
            if _said_the_hidden_name(request, block):
                issues.append(ValidationIssue("fooled_names_hero", "Someone who takes the hero for somebody else says "
                                              "the hero's own name; they know only whom they take them for.", block.block_id))
            unknown_evidence = set(block.evidence_refs).difference(evidence_ids)
            if unknown_evidence:
                issues.append(ValidationIssue("unknown_evidence", f"Unknown evidence references: {sorted(unknown_evidence)}", block.block_id))
            if not set(block.evidence_refs).issubset(set(beat.evidence_refs)):
                issues.append(ValidationIssue("unplanned_evidence", "Block references evidence not approved for its beat.", block.block_id))
            unknown_claims = set(block.claim_refs).difference(allowed_claims)
            if unknown_claims:
                issues.append(ValidationIssue("unapproved_claim", f"Unapproved claim references: {sorted(unknown_claims)}", block.block_id))
            if not set(beat.required_claim_refs).issubset(set(block.claim_refs)):
                issues.append(ValidationIssue("missing_claim_ref", "Block omitted a required authoritative claim reference.", block.block_id))
            text = block.text.strip()
            if not text:
                issues.append(ValidationIssue("empty_block", "Block text is empty.", block.block_id))
                continue
            normalized = " ".join(text.casefold().split())
            if normalized in seen_text:
                issues.append(ValidationIssue("duplicate_text", "Visible text repeats another block.", block.block_id))
            seen_text.add(normalized)
            if _LABEL_PREFIX.match(text):
                issues.append(ValidationIssue("legacy_label_prefix", "Visible prose contains a legacy presentation label.", block.block_id))
            if "�" in text or any(marker in text.casefold() for marker in _TRUNCATION_MARKERS):
                issues.append(ValidationIssue("malformed_or_truncated", "Output contains malformed or truncated text.", block.block_id))
            if block.metadata.get("empty_quote"):
                issues.append(ValidationIssue("empty_quote", "A quote is marked to someone with no words in it; describe "
                                              "them as anyone else, and mark only what is said aloud.", block.block_id))
            scripts = _scripts(text)
            if "latin" in scripts and len(scripts) > 1 and not block.metadata.get("allow_multiscript"):
                issues.append(ValidationIssue("mixed_script_corruption", f"Unexpected mixed scripts: {sorted(scripts)}", block.block_id))
            if block.kind is BeatKind.DIALOGUE and text.count('"') % 2 == 1:
                issues.append(ValidationIssue("unbalanced_quote", "Dialogue contains an unbalanced quote.", block.block_id))

        evidence_text = " ".join(" ".join(record.content.casefold().split()) for record in evidence)
        coin_words = tuple(str(word).casefold() for word in request.metadata.get("coin_words") or ())
        for block in blocks:
            invented = _unsupported_material(block.text, evidence_text, coin_words,
                                             gear_facts=tuple(request.metadata.get("gear_facts") or ()))
            if invented:
                issues.append(ValidationIssue(
                    "unsupported_material_claim",
                    f"The prose states what the rules did not: {', '.join(invented)}.", block.block_id))

        market = request.metadata.get("market_words")
        if isinstance(market, Mapping):  # the narrator's shortage and plenty claims, by the good named (17, Q-14)
            from app.apps.rpg.rules.economy.story import wrong_claims

            for block in blocks:
                if block.kind is BeatKind.DIALOGUE:  # a person may be wrong about the market; the narrator may not
                    continue
                wrong = wrong_claims(block.text, market)
                if wrong:
                    issues.append(ValidationIssue(
                        "unsupported_market_claim", f"The prose says of the market what it does not bear out: "
                        f"{', '.join(wrong)}.", block.block_id))

        minors = request.metadata.get("minor_names")
        if minors:  # no harm to a child or a youth is claimed, whatever the turn committed (family.md, 4, Q-387)
            from app.apps.rpg.rules.family.safety import harm_claimed

            for block in blocks:
                if block.kind is BeatKind.DIALOGUE:
                    continue
                harmed = harm_claimed(block.text, [str(name) for name in minors])
                if harmed:
                    issues.append(ValidationIssue(
                        "claimed_harm_to_minor", f"The prose claims harm to a child: {', '.join(harmed)}.",
                        block.block_id))

        lives = request.metadata.get("life_facts")
        if isinstance(lives, Mapping) and lives:  # the world's people's weddings, births and deaths, by subject
            from app.apps.rpg.rules.family.claims import claimed  # (living-world.md, section 6; Q-14)

            for block in blocks:
                if block.kind is BeatKind.DIALOGUE:  # a person may repeat a rumour; the narrator may not
                    continue
                wrong = claimed(block.text, lives)
                if wrong:
                    issues.append(ValidationIssue(
                        "unsupported_life_claim", f"The prose claims what was not committed: {', '.join(wrong)}.",
                        block.block_id))

        land = request.metadata.get("nature_facts")
        if isinstance(land, Mapping) and land:  # a flood or a wildfire the hero knows nothing of (living-nature.md, 7)
            from app.apps.rpg.rules.nature.claims import claimed as nature_claimed

            for block in blocks:
                if block.kind is not BeatKind.DIALOGUE and (wrong := nature_claimed(block.text, land, evidence_text)):
                    issues.append(ValidationIssue(
                        "unsupported_nature_claim", f"The prose tells of what isn't there: {', '.join(wrong)}.",
                        block.block_id))

        beasts = request.metadata.get("animal_facts")
        if isinstance(beasts, Mapping) and beasts:  # an animal the hero hasn't, or theirs where it isn't (section 7)
            from app.apps.rpg.rules.nature.animal_told import claimed as animal_claimed

            for block in blocks:
                if block.kind is not BeatKind.DIALOGUE and (wrong := animal_claimed(block.text, beasts, evidence_text)):
                    issues.append(ValidationIssue(
                        "unsupported_animal_claim", f"The prose claims what isn't so: {', '.join(wrong)}.",
                        block.block_id))

        health = request.metadata.get("health_facts")
        if isinstance(health, Mapping) and health:  # who is ill and who is over it (disease-and-medicine.md, 9; Q-14)
            from app.apps.rpg.rules.health.claims import claimed as health_claimed

            for block in blocks:
                if block.kind is BeatKind.DIALOGUE:
                    continue
                wrong = health_claimed(block.text, health, evidence_text)
                if wrong:
                    issues.append(ValidationIssue(
                        "unsupported_health_claim", f"The prose claims what was not committed: {', '.join(wrong)}.",
                        block.block_id))

        changed = request.metadata.get("fact_claims")
        if isinstance(changed, Mapping) and changed:  # what the world's facts change: prices, a seller, who is gone
            from app.apps.rpg.rules.fact_claims import claimed as claimed_changes  # (delayed-consequences.md, 8; Q-898)

            told = [record.content for record in evidence]
            for block in blocks:
                if block.kind is BeatKind.DIALOGUE:  # a person may be wrong about it; the narrator may not
                    continue
                wrong = claimed_changes(block.text, changed, told)
                if wrong:  # the same words whether it is untrue or only unheard of: the refusal tells nothing
                    issues.append(ValidationIssue(
                        "unsupported_fact_claim", "The prose says something has changed that nothing in this turn or "
                        f"in what the player knows bears out: {', '.join(wrong)}.", block.block_id))

        places = request.metadata.get("place_facts")
        if isinstance(places, Mapping) and places:  # a building in ruins or whole (building-and-places.md, 13)
            from app.apps.rpg.rules.places.claims import claimed as claimed_places

            told = [record.content for record in evidence]
            for block in blocks:
                if block.kind is BeatKind.DIALOGUE:  # a person may be wrong about it; the narrator may not
                    continue
                wrong = claimed_places(block.text, places, told)
                if wrong:  # as above: the same words, untrue or unheard of
                    issues.append(ValidationIssue(
                        "unsupported_place_claim", "The prose says of a place what nothing in this turn or in what the "
                        f"player knows bears out: {', '.join(wrong)}.", block.block_id))

        games = request.metadata.get("game_facts")
        if isinstance(games, Mapping) and games:  # who won a game or a contest (leisure.md, 4)
            from app.apps.rpg.rules.leisure_claims import claimed as claimed_games

            told = [record.content for record in evidence]
            for block in blocks:
                wrong = [] if block.kind is BeatKind.DIALOGUE else claimed_games(block.text, games, told)
                if wrong:
                    issues.append(ValidationIssue(
                        "unsupported_game_claim", f"The prose says of a game what didn't happen: {', '.join(wrong)}.",
                        block.block_id))

        claim_issues, claim_metadata = validate_claims(
            request,
            plan,
            evidence,
            blocks,
        )
        issues.extend(claim_issues)
        required_beats = {beat.beat_id for beat in plan.beats if beat.required}
        missing = required_beats.difference(seen_beats)
        if missing:
            issues.append(ValidationIssue("missing_required_beats", f"Missing required beats: {sorted(missing)}"))
        sequences = [block.sequence for block in blocks]
        if sequences != sorted(sequences) or len(sequences) != len(set(sequences)):
            issues.append(ValidationIssue("invalid_sequence", "Blocks are not in a unique ascending sequence."))
        words = _word_count(blocks)
        words = _word_count(blocks)
        if words > plan.word_budget[1] * _LENGTH_SLACK:
            issues.append(ValidationIssue(TOO_LONG, f"It is {words} words long; at most {plan.word_budget[1]} are wanted."))
        return ValidationReport(
            passed=not issues,
            issues=tuple(issues),
            metadata={
                **dict(claim_metadata),
                "grounding_passed": not issues,
            },
        )


class NarrativeRepairer:
    """Apply only mechanically safe repairs that do not invent new meaning."""

    def repair(self, plan: NarrativePlan, blocks: Sequence[NarrativeBlock]) -> tuple[tuple[NarrativeBlock, ...], tuple[str, ...]]:
        expected = {beat.beat_id: beat for beat in plan.beats}
        repaired: list[NarrativeBlock] = []
        history: list[str] = []
        seen_text: set[str] = set()
        for block in sorted(blocks, key=lambda item: (item.sequence, item.block_id)):
            beat = expected.get(block.beat_id)
            if beat is None:
                history.append(f"removed_unplanned:{block.block_id}")
                continue
            text = _WHITESPACE.sub(" ", _LABEL_PREFIX.sub("", block.text)).strip()
            normalized = " ".join(text.casefold().split())
            if normalized in seen_text:
                if not beat.required:  # an optional beat that only repeats another says nothing: it is left out
                    history.append(f"removed_duplicate:{block.block_id}")
                    continue
                purpose = beat.purpose.value.replace("_", " ").capitalize()
                text = f"{purpose}: {text}"
                normalized = " ".join(text.casefold().split())
                history.append(f"contextualized_duplicate:{block.block_id}")
            seen_text.add(normalized)
            if text != block.text and not any(item.endswith(block.block_id) for item in history):
                history.append(f"normalized_text:{block.block_id}")
            repaired.append(
                replace(
                    block,
                    sequence=beat.sequence,
                    kind=beat.kind,
                    purpose=beat.purpose,
                    speaker_id=beat.speaker_id,
                    evidence_refs=beat.evidence_refs,
                    claim_refs=beat.required_claim_refs,
                    text=text,
                    metadata=_reanchored(block, text),
                )
            )
        return tuple(sorted(repaired, key=lambda block: block.sequence)), tuple(history)


def _reanchored(block: NarrativeBlock, text: str) -> Mapping[str, Any]:
    """The block's metadata for its repaired ``text``: each marked quote found again, in order, in the new text
    (whitespace collapsed, a label taken off), so its span still covers its own words (scene-prose.md, 2); a quote
    the repair changed is dropped, read in the narrator's voice."""
    quotes = block.metadata.get("quotes")
    if text == block.text or not isinstance(quotes, (list, tuple)) or not quotes:
        return block.metadata
    kept: list[dict[str, Any]] = []
    at = 0
    for quote in sorted((row for row in quotes if isinstance(row, Mapping)), key=lambda row: int(row.get("start") or 0)):
        start, end = quote.get("start"), quote.get("end")
        if not (isinstance(start, int) and isinstance(end, int) and 0 <= start < end <= len(block.text)):
            continue
        words = _WHITESPACE.sub(" ", block.text[start:end]).strip()
        # Where it falls in the text as the repair collapses it: searched from there first, so the same words said
        # earlier in the block (the hero's "No." before theirs) are never taken for it.
        near = len(_WHITESPACE.sub(" ", _LABEL_PREFIX.sub("", block.text[:start])).lstrip())
        found = text.find(words, max(at, near)) if words else -1
        if found < 0 and words:
            found = text.find(words, at)
        if found < 0:
            continue
        kept.append({**quote, "start": found, "end": found + len(words)})
        at = found + len(words)
    metadata = {key: value for key, value in block.metadata.items() if key != "quotes"}
    return {**metadata, **({"quotes": kept} if kept else {})}


@dataclass(frozen=True)
class ValidatedWriterResult:
    writer_result: WriterResult
    validation: ValidationReport
    fallback_used: bool


class NarrativeProviderRequiredError(RuntimeError):
    """Raised when live dialogue prose cannot be produced by the provider."""


def _fallback_diagnostics(
    result: ValidatedWriterResult,
    *,
    reason: str,
    issues: Sequence[ValidationIssue] = (),
    provider_required: bool = False,
) -> ValidatedWriterResult:
    metadata = dict(result.writer_result.raw_metadata or {})
    metadata["provider_fallback_reason"] = reason
    if provider_required:
        metadata[PROVIDER_REQUIRED_FALLBACK] = True
    if issues:
        metadata["provider_validation_issues"] = sorted(
            {str(issue.code) for issue in issues if str(issue.code).strip()}
        )
    return replace(
        result,
        writer_result=replace(result.writer_result, raw_metadata=metadata),
    )


def _repair_provider_claims(
    request: TurnPresentationRequest,
    plan: NarrativePlan,
    evidence: Sequence[EvidenceRecord],
    blocks: Sequence[NarrativeBlock],
    report: ValidationReport,
    validator: NarrativeValidator,
) -> tuple[tuple[NarrativeBlock, ...], ValidationReport] | None:
    issue_codes = {issue.code for issue in report.issues}
    if not issue_codes or not issue_codes.issubset(_REPAIRABLE_PROVIDER_CLAIM_ISSUES):
        return None
    stripped = tuple(
        replace(
            block,
            claims=(),
            metadata={
                **dict(block.metadata),
                "provider_claim_repair": True,
            },
        )
        for block in blocks
    )
    repaired = infer_claims(request, plan, evidence, stripped)
    repaired_report = validator.validate(request, plan, evidence, repaired)
    return repaired, repaired_report


def _prepare(
    request: TurnPresentationRequest,
    plan: NarrativePlan,
    evidence: Sequence[EvidenceRecord],
    result: WriterResult,
) -> WriterResult:
    return replace(
        result,
        blocks=infer_claims(request, plan, evidence, result.blocks),
    )


def _validated_fallback(
    request: TurnPresentationRequest,
    plan: NarrativePlan,
    evidence: Sequence[EvidenceRecord],
    fallback_writer: NarrativeWriter,
    validator: NarrativeValidator,
    repairer: NarrativeRepairer,
) -> ValidatedWriterResult:
    fallback = _prepare(
        request,
        plan,
        evidence,
        fallback_writer.write(request, plan, evidence),
    )
    report = validator.validate(request, plan, evidence, fallback.blocks)
    if report.passed:
        return ValidatedWriterResult(fallback, report, True)
    repaired, history = repairer.repair(plan, fallback.blocks)
    repaired = infer_claims(request, plan, evidence, repaired)
    repaired_report = validator.validate(request, plan, evidence, repaired)
    return ValidatedWriterResult(
        replace(fallback, blocks=repaired),
        replace(repaired_report, repair_history=history),
        True,
    )


ODD_THING = "odd_thing_told"
_REVISION_GUIDANCE = {
    "unsupported_claim_text": (
        "A claim's text is not supported by its cited evidence. Each claim must be about what its "
        "approved_evidence is about (the place or person it names) and say only what that evidence holds, in your "
        "own words; mood and gesture may color the prose but are not claims, and no new facts may appear."
    ),
    "claim_scope_mismatch": "Each claim's scope must equal its beat's evidence_scope.",
    "missing_semantic_claim": "Include a claim for every required_claim_id in the beat's claim_contract.",
    "missing_claim_ref": "Include a claim for every required_claim_id in the beat's claim_contract.",
    "claim_unknown_evidence": "Cite only evidence IDs from that beat's approved_evidence.",
    "claim_unplanned_evidence": "Cite only evidence IDs from that beat's approved_evidence.",
    "unknown_evidence": "Cite only evidence IDs from that beat's approved_evidence.",
    "unplanned_evidence": "Cite only evidence IDs from that beat's approved_evidence.",
    "claim_authority_unsupported": "Give each claim the authority its evidence carries.",
    "duplicate_text": "Do not repeat a sentence in more than one block.",
    ODD_THING: (
        "The scene told an odd thing nobody gave you, as named in its problem: a player would look into it, and there "
        "is nothing behind it. Write the scene again without it and without another in its place. If the player asked "
        "about it, there is no such thing here, or it is exactly what it looks like for a dull, ordinary reason."
    ),
}


def revision_feedback(report: ValidationReport) -> dict[str, Any]:
    """What the writer is told after its prose failed validation (one revision per turn)."""
    issues = [
        {"code": issue.code, "problem": issue.message, "block_id": issue.block_id}
        for issue in report.issues
    ]
    guidance = list(dict.fromkeys(_REVISION_GUIDANCE.get(issue.code, issue.message) for issue in report.issues))
    return {"reason": "validation_failed", "failed_checks": issues, "instructions": guidance}


class _AnyLength(NarrativeValidator):
    """Another validator, which lets a scene's length be."""

    def __init__(self, validator: NarrativeValidator) -> None:
        self._validator = validator

    def validate(self, *args: Any, **kwargs: Any) -> ValidationReport:
        report = self._validator.validate(*args, **kwargs)
        issues = tuple(issue for issue in report.issues if issue.code != TOO_LONG)
        return replace(report, passed=not issues, issues=issues,
                       metadata={**dict(report.metadata), "grounding_passed": not issues})


def _validate_and_repair(
    request: TurnPresentationRequest,
    plan: NarrativePlan,
    evidence: Sequence[EvidenceRecord],
    result: WriterResult,
    validator: NarrativeValidator,
    repairer: NarrativeRepairer,
    *,
    any_length: bool = False,
) -> tuple[ValidatedWriterResult | None, ValidationReport]:
    """The validated result after deterministic and claim repair, or the last failing report. ``any_length``: a scene
    already written again is shown however long it is, since what stands in for it is the rules' own words."""
    if any_length:
        validator = _AnyLength(validator)
    report = validator.validate(request, plan, evidence, result.blocks)
    if report.passed:
        return ValidatedWriterResult(result, report, False), report
    repaired, history = repairer.repair(plan, result.blocks)
    repaired = infer_claims(request, plan, evidence, repaired)
    repaired_report = validator.validate(request, plan, evidence, repaired)
    if repaired_report.passed:
        return ValidatedWriterResult(
            replace(result, blocks=repaired),
            replace(repaired_report, repair_history=history),
            False,
        ), repaired_report
    claim_repair = _repair_provider_claims(request, plan, evidence, repaired, repaired_report, validator)
    if claim_repair is not None:
        claim_repaired, claim_report = claim_repair
        if claim_report.passed:
            return ValidatedWriterResult(
                replace(result, blocks=claim_repaired),
                replace(claim_report, repair_history=(*history, "repaired_provider_claims")),
                False,
            ), claim_report
    return None, repaired_report


def _record_outcome(validated: ValidatedWriterResult | None, report: ValidationReport) -> None:
    """The writer's call as the recorder keeps it: accepted, repaired, or refused with the checks it failed."""
    if validated is None:
        attach_outcome("refused", ",".join(sorted({issue.code for issue in report.issues})))
    else:
        repairs = validated.validation.repair_history
        attach_outcome("repaired" if repairs else "accepted", ",".join(str(row) for row in repairs))


def _revise_with_feedback(
    request: TurnPresentationRequest,
    plan: NarrativePlan,
    evidence: Sequence[EvidenceRecord],
    writer: NarrativeWriter,
    validator: NarrativeValidator,
    repairer: NarrativeRepairer,
    failed: ValidationReport,
) -> ValidatedWriterResult | None:
    """Ask the provider once more, telling it which checks failed; None if that fails too."""
    feedback = revision_feedback(failed)
    revised_request = replace(
        request,
        metadata={**dict(request.metadata), "narrative_revision_feedback": feedback},
    )
    try:
        with _draft_of(request):
            revised = _prepare(revised_request, plan, evidence, writer.write(revised_request, plan, evidence))
    except Exception:
        logger.warning("rpg narrative revision call failed", exc_info=True)
        return None
    validated, still_failing = _validate_and_repair(
        request, plan, evidence, revised, validator, repairer, any_length=True)
    _record_outcome(validated, still_failing)
    if validated is None:
        logger.info(
            "rpg narrative revision still failed validation (%s)",
            ",".join(sorted({issue.code for issue in still_failing.issues})),
        )
        return None
    metadata = dict(validated.writer_result.raw_metadata or {})
    metadata["provider_revision_feedback"] = sorted({str(issue["code"]) for issue in feedback["failed_checks"]})
    return replace(
        validated,
        writer_result=replace(validated.writer_result, raw_metadata=metadata),
        validation=replace(
            validated.validation,
            repair_history=("provider_revision_with_feedback", *validated.validation.repair_history),
        ),
    )


def _read_for_odd(request: TurnPresentationRequest) -> bool:
    """Whether the scene is a deep quest's, which is read once more before it is shown (deep-quests.md, 6; Q-848). A
    speaker's answer is read where it is written (``session/turn/dialogue.py``) and is adopted, never written here."""
    return request.metadata.get("read_for_odd") is True


def _draft_of(request: TurnPresentationRequest) -> Any:
    from app.apps.rpg.narration.narration_drafts import no_draft

    return no_draft() if _read_for_odd(request) else nullcontext()


def _odd_in(
    request: TurnPresentationRequest, plan: NarrativePlan, evidence: Sequence[EvidenceRecord],
    blocks: Sequence[NarrativeBlock],
) -> tuple[str, ...]:
    from app.apps.rpg.narration.odd_check import odd_things

    given = {key: value for key, value in writer_payload(request, plan, evidence).items()
             if key not in {"schema_version", "request_id", "turn_id", "player_input", "forbidden_rules", "output_contract"}}
    return odd_things("\n\n".join(block.text for block in blocks), given, request.player_input)


def _nothing_odd(
    request: TurnPresentationRequest,
    plan: NarrativePlan,
    evidence: Sequence[EvidenceRecord],
    writer: NarrativeWriter,
    validator: NarrativeValidator,
    repairer: NarrativeRepairer,
    written: ValidatedWriterResult,
    *,
    revised: bool,
) -> tuple[ValidatedWriterResult | None, ValidationReport]:
    """The scene with nothing odd in it that its writer wasn't given: as it was written, else written once more told
    what was odd, else less the sentences that tell it. None when too little is left to show."""
    from app.apps.rpg.narration.odd_check import without

    odd = _odd_in(request, plan, evidence, written.writer_result.blocks)
    if not odd:
        return written, written.validation
    told = ValidationReport(passed=False, issues=(ValidationIssue(ODD_THING, f"It told: {' | '.join(odd)}"),))
    tries = [(written, odd)]
    if not revised:  # one revision a turn
        again = _revise_with_feedback(request, plan, evidence, writer, validator, repairer, told)
        if again is not None:
            odd = _odd_in(request, plan, evidence, again.writer_result.blocks)
            if not odd:
                return again, again.validation
            tries.insert(0, (again, odd))
    for scene, odd in tries:
        cut = [block if text == block.text else replace(block, text=text, claims=(), metadata=_reanchored(block, text))
               for block in scene.writer_result.blocks if (text := without(block.text, odd))]
        blocks = infer_claims(request, plan, evidence, cut)
        report = _AnyLength(validator).validate(request, plan, evidence, blocks)
        if report.passed:
            history = (*scene.validation.repair_history, "odd_thing_left_out")
            return replace(scene, writer_result=replace(scene.writer_result, blocks=blocks),
                           validation=replace(report, repair_history=history)), report
    return None, told


@model_call("narrator")
def write_validate_repair(
    request: TurnPresentationRequest,
    plan: NarrativePlan,
    evidence: Sequence[EvidenceRecord],
    writer: NarrativeWriter,
    *,
    validator: NarrativeValidator | None = None,
    repairer: NarrativeRepairer | None = None,
    fallback_writer: NarrativeWriter | None = None,
    allow_deterministic_fallback: bool = True,
) -> ValidatedWriterResult:
    validator = validator or NarrativeValidator()
    repairer = repairer or NarrativeRepairer()
    fallback_writer = fallback_writer or DeterministicNarrativeWriter()
    try:
        with _draft_of(request):
            written = writer.write(request, plan, evidence)
        result = _prepare(request, plan, evidence, written)
    except Exception as exc:
        from app.apps.rpg.foundation.model_calls import record_model_failure

        attach_outcome("fallback", type(exc).__name__)
        record_model_failure("narrative_writer")  # the storyteller is down or too slow: the turn says so (RQ-8.8)
        if not allow_deterministic_fallback:
            logger.warning("rpg narrative provider failed; publishing validated fallback prose", exc_info=True)
        fallback = _validated_fallback(
            request,
            plan,
            evidence,
            fallback_writer,
            validator,
            repairer,
        )
        return _fallback_diagnostics(
            fallback,
            reason=f"writer_exception:{type(exc).__name__}",
            provider_required=not allow_deterministic_fallback,
        )
    if not allow_deterministic_fallback and result.source != "structured_provider":
        raise NarrativeProviderRequiredError(
            "LLM-authored dialogue is required; deterministic prose is not publishable"
        )

    validated, failed = _validate_and_repair(request, plan, evidence, result, validator, repairer)
    _record_outcome(validated, failed)
    revised = validated is None and result.source == "structured_provider"
    if revised:
        validated = _revise_with_feedback(request, plan, evidence, writer, validator, repairer, failed)
        if validated is None:  # a first writing whose only fault was its length still beats the rules' own words
            validated, _ = _validate_and_repair(request, plan, evidence, result, validator, repairer, any_length=True)
    if validated is not None and result.source == "structured_provider" and _read_for_odd(request):
        validated, failed = _nothing_odd(
            request, plan, evidence, writer, validator, repairer, validated, revised=revised)
    if validated is not None:
        return validated
    repaired_report = failed
    if not allow_deterministic_fallback:
        logger.warning(
            "rpg narrative prose failed validation after repair (%s); publishing validated fallback prose",
            ",".join(sorted({issue.code for issue in repaired_report.issues})),
        )
    fallback = _validated_fallback(
        request,
        plan,
        evidence,
        fallback_writer,
        validator,
        repairer,
    )
    return _fallback_diagnostics(
        fallback,
        reason="provider_validation_failed_after_repair",
        issues=repaired_report.issues,
        provider_required=not allow_deterministic_fallback,
    )
