"""Painted pictures for a world's campaigns (docs/rpg/design/looks.md, "Painted mode"; Q-284, Q-287 to Q-291).

A world is drawn (the default) or painted, chosen in the World Forge (``pictures`` in the world's metadata). In a
painted world, the people, creatures and item kinds a campaign's hero has met become **campaign targets**: image
targets of the world scoped to the campaign (migration 0226), one per person, per creature and per item kind and
material, each painted from its look (the same record the parts kit draws) and fingerprinted by it, so a changed look
marks its image out of date. Painting runs only when the owner asks (``generate_campaign_images``), never during a
turn or a call (Q-287).

Play asks ``session_images``: in a painted world, the ready images by thing (``creature:{id}``, ``person:{id}``,
``item:{kind}:{material}``): the world's own portraits for its own people and creatures, the campaign's targets for the
rest; and the world's map paint (``surface:{style}:{name}``, ``backdrop:{map_id}:{terrain_key}``, ``map_paint``). A
drawn world, or a thing with no ready image, shows its drawing.

"Met" is read from what the campaign keeps: a creature the bestiary has met, a person who remembers the hero or is in
the party, an item kind and material the hero carries. Only those (Q-289), and the hero themselves, for the portrait on
their card (``person:player``).
"""
from __future__ import annotations

import json
from typing import Any, Callable, Mapping, Sequence

from app.persistence.unit_of_work import unit_of_work
from app.prompts import prompt_template
from app.security.tenant_context import current_tenant

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as sections
from app.apps.rpg.foundation.state.sections import MetaSection
from .generation_jobs import canonical_hash
from .lifecycle_service import require_world_writable
from app.apps.rpg.genesis.worlds.world_images import LATEST_ERROR, sync_world_image_jobs
from app.apps.rpg.rules.creature_kinds import kind_of
from app.apps.rpg.world.looks import campaign_style, creature_look, hero_look, item_look, person_look, with_face

PICTURE_MODES = ("drawn", "painted")
# A world's campaigns read, newest first: enough for an owner's play, bounded for the request.
CAMPAIGNS_READ = 20
_IMAGE_PROMPT_VERSION = "campaign-look-v1"

_CREATURE_PROMPT = prompt_template(
    "rpg.worlds_campaign_images.creature", "1",
    "{genre} RPG bestiary portrait of {name}: {body}. One complete creature, full body in a three-quarter view, "
    "its silhouette clear of a simple {setting} backdrop. {style} No text, labels, logos, watermarks, UI, duplicate "
    "creatures, extra limbs or malformed anatomy.")
_PERSON_PROMPT = prompt_template(
    "rpg.worlds_campaign_images.person", "1",
    "{genre} RPG character portrait of {name}, {role}: {body}. Chest-up, eye-level, three-quarter view, the face "
    "about a third of the frame, a simple out-of-focus backdrop. {style} No text, logos, watermarks, UI, extra "
    "fingers, distorted ears or fused clothing.")
_ITEM_PROMPT = prompt_template(
    "rpg.worlds_campaign_images.item", "1",
    "{genre} RPG inventory icon of a {body}. One object, centred, a clean readable silhouette on a plain dark "
    "backdrop. {style} No text, labels, logos, watermarks, UI or hands.")
_STYLE_WORDS = {
    "village": "Painted storybook illustration, warm lantern light, rich earthy colour.",
    "cyber": "Neon-lit cyberpunk illustration, cool rim light with magenta and cyan accents.",
}


def _words(value: Any) -> str:
    return str(value or "").replace("_", " ").strip()


def picture_mode(world: Mapping[str, Any] | None) -> str:
    """A world's choice (Q-284): ``painted`` only where its metadata says so; otherwise ``drawn``."""
    metadata = world.get("metadata") if isinstance(world, Mapping) else None
    mode = metadata.get("pictures") if isinstance(metadata, Mapping) else None
    return "painted" if mode == "painted" else "drawn"


def set_picture_mode(world_id: str, mode: str, *, database: Any | None = None) -> dict[str, Any]:
    """The world's choice of drawn or painted pictures, kept in its metadata."""
    if mode not in PICTURE_MODES:
        raise ValueError(f"invalid_picture_mode:{mode}")
    context = current_tenant()
    with unit_of_work(database) as work:
        require_world_writable(work, context, world_id)
        work.connection.execute(
            "UPDATE omnix_rpg_worlds SET metadata_jsonb = COALESCE(metadata_jsonb, '{}'::jsonb) || %s::jsonb, "
            "updated_at = CURRENT_TIMESTAMP WHERE workspace_id = %s AND id = %s",
            (json.dumps({"pictures": mode}), context.workspace_id, world_id))
        work.commit()
    return {"ok": True, "world_id": world_id, "mode": mode}


# --- what a campaign's hero has met, as targets --------------------------------------------------------------------

def _creature_body(look: Mapping[str, Any]) -> str:
    colours = look.get("colours") if isinstance(look.get("colours"), Mapping) else {}
    parts = [f"a {_words(look.get('size'))} {_words(look.get('build'))} {_words(look.get('plan'))}",
             f"covered in {_words(look.get('covering'))}, {_words(colours.get('base'))} with "
             f"{_words(colours.get('accent'))} accents and {_words(colours.get('eye'))} eyes"]
    if look.get("pattern") not in (None, "", "none"):
        parts.append(f"{_words(look.get('pattern'))} markings")
    for part in ("head", "legs", "tail", "wings", "horns"):
        if look.get(part) not in (None, "", "none"):
            parts.append(f"{_words(look.get(part))} {part}")
    extras = [_words(extra) for extra in look.get("extras") or ()]
    if extras:
        parts.append("with " + ", ".join(extras))
    if look.get("glow"):
        parts.append("faintly glowing")
    return "; ".join(parts)


def _person_body(look: Mapping[str, Any]) -> str:
    parts = [f"{_words(look.get('age'))}, {_words(look.get('build'))} build, {_words(look.get('skin'))} skin",
             f"{_words(look.get('hair'))} {_words(look.get('hair_colour'))} hair",
             f"dressed as a {_words(look.get('outfit'))} in {_words(look.get('colour'))} with "
             f"{_words(look.get('trim'))} trim"]
    if look.get("beard") not in (None, "", "none"):
        parts.append(f"a {_words(look.get('beard'))} beard")
    if look.get("headwear") not in (None, "", "none"):
        parts.append(f"wearing a {_words(look.get('headwear'))}")
    if look.get("accessory") not in (None, "", "none"):
        parts.append(f"with a {_words(look.get('accessory'))}")
    return "; ".join(parts)


def _item_body(look: Mapping[str, Any]) -> str:
    glow = {"faint": ", faintly glowing", "bright": ", glowing brightly"}.get(str(look.get("glow")), "")
    return f"{_words(look.get('material'))} {_words(look.get('kind'))}, {_words(look.get('colour'))} accents{glow}"


def _target(campaign_id: str, key: str, *, thing: str, name: str, look: Mapping[str, Any], prompt: str,
            campaign_title: str) -> dict[str, Any]:
    return {
        "target_id": f"campaign:{campaign_id}:{key}",
        "campaign_id": campaign_id,
        "target_type": thing,
        "entity_id": key,
        "role": "icon" if thing == "item" else "portrait",
        # The look's fingerprint (Q-288): a changed look marks the image out of date.
        "source_content_hash": canonical_hash({"look": dict(look), "name": name,
                                               "image_prompt_version": _IMAGE_PROMPT_VERSION}),
        "suggested_prompt": prompt,
        "metadata": {"topic_id": "met", "thing": thing, "key": key, "entity_name": name,
                     "campaign_id": campaign_id, "campaign_title": campaign_title},
    }


def hero_portrait(document: Mapping[str, Any], *, genre: str = "", drawing: int = 0,
                  face: Mapping[str, Any] | None = None) -> dict[str, Any] | None:
    """The campaign's hero as a picture of them is painted: their name, their look and its prompt; None while they have
    no name. ``drawing`` is another drawing of them (``hero_look``), and ``face`` one that was chosen before."""
    style = campaign_style(document)
    simulation = _d(sections.simulation_state_of(document))
    hero = {**_d(sections.player_state_of(simulation)), **_d(_d(document.get("state")).get("player"))}
    name = _s(hero.get("name"))
    if not name:
        return None
    look = with_face(hero_look(hero, style=style, drawing=drawing), face or {})
    return {"name": name, "look": look, "prompt": _PERSON_PROMPT.format(
        genre=_words(genre) or "fantasy", name=name, role=_s(hero.get("class")) or "an adventurer",
        body=_person_body(look), style=_STYLE_WORDS.get(style, ""))}


def met_targets(document: Mapping[str, Any], *, campaign_id: str, campaign_title: str = "",
                world_own: frozenset[str] = frozenset(), genre: str = "") -> list[dict[str, Any]]:
    """The campaign targets for the hero of ``document`` and what they have met, less the world's own people and creatures
    (``world_own``: ids the world paints itself), in a stable order."""
    style = campaign_style(document)
    style_words = _STYLE_WORDS.get(style, "")
    genre_words = _words(genre) or "fantasy"
    simulation = _d(sections.simulation_state_of(document))
    targets: dict[str, dict[str, Any]] = {}

    creatures = _d(_d(sections.campaign_mechanics_of(simulation)).get("creatures"))
    for definition_id, entry in sorted(_d(_d(sections.ecology_of(simulation)).get("bestiary")).items()):
        if not int(_d(entry).get("met") or 0) or str(definition_id) in world_own:
            continue
        definition = _d(creatures.get(definition_id))
        name = _s(definition.get("name")) or str(definition_id)
        look = creature_look(definition, key=str(definition_id), style=style, kind=kind_of(definition))
        key = f"creature:{definition_id}"
        targets[key] = _target(campaign_id, key, thing="creature", name=name, look=look, campaign_title=campaign_title,
                               prompt=_CREATURE_PROMPT.format(genre=genre_words, name=name, body=_creature_body(look),
                                                              setting="city" if style == "cyber" else "wild",
                                                              style=style_words))

    world = _d(sections.world_model_of(simulation))
    people = {**_d(sections.npc_index_of(simulation)), **_d(world.get("npcs"))}
    party = _d(sections.party_state_of(_d(sections.player_state_of(simulation))))
    met_people = {*map(str, _d(sections.people_memory_of(simulation))),
                  *(_s(_d(row).get("npc_id")) for row in _l(party.get("companions")))}
    for npc_id in sorted(npc_id for npc_id in met_people if npc_id and npc_id not in world_own):
        person = _d(people.get(npc_id))
        name = _s(person.get("name"))
        if not name:
            continue
        look = person_look(person, key=npc_id, style=style)
        key = f"person:{npc_id}"
        role = _s(person.get("role") or person.get("occupation")) or "a local"
        targets[key] = _target(campaign_id, key, thing="person", name=name, look=look, campaign_title=campaign_title,
                               prompt=_PERSON_PROMPT.format(genre=genre_words, name=name, role=role,
                                                            body=_person_body(look), style=style_words))

    hero = hero_portrait(document, genre=genre)
    if hero:
        targets["person:player"] = _target(campaign_id, "person:player", thing="person", campaign_title=campaign_title, **hero)
    for item in _l(_d(_d(document.get("state")).get("player")).get("inventory")):
        item = _d(item)
        if not item:
            continue
        look = item_look(item, key=_s(item.get("item_id") or item.get("id") or item.get("name")), style=style)
        key = f"item:{look['kind']}:{look['material']}"  # one per kind and material (Q-290)
        if key in targets:
            continue
        thing_look = {"style": style, "kind": look["kind"], "material": look["material"], "colour": look["colour"],
                      "glow": look["glow"]}
        targets[key] = _target(campaign_id, key, thing="item", name=f"{_words(look['material'])} {_words(look['kind'])}",
                               look=thing_look, campaign_title=campaign_title,
                               prompt=_ITEM_PROMPT.format(genre=genre_words, body=_item_body(thing_look),
                                                          style=style_words))
    return [targets[key] for key in sorted(targets)]


# --- the World Forge's section -------------------------------------------------------------------------------------

def _world_own(work: Any, context: Any, world_id: str) -> frozenset[str]:
    """The people and creatures the world paints itself: its own portrait targets' entities."""
    rows = work.connection.execute(
        "SELECT entity_id FROM omnix_rpg_world_image_targets WHERE workspace_id = %s AND world_id = %s "
        "AND campaign_id IS NULL AND role = 'portrait' AND entity_id <> ''",
        (context.workspace_id, world_id)).fetchall()
    return frozenset(str(row[0]) for row in rows)


def _world_campaigns(work: Any, context: Any, world_id: str) -> list[tuple[str, str]]:
    rows = work.connection.execute(
        "SELECT id, title FROM omnix_rpg_campaigns WHERE workspace_id = %s AND status = 'active' "
        "AND summary_jsonb #>> '{manifest,world_id}' = %s ORDER BY updated_at DESC, id DESC LIMIT %s",
        (context.workspace_id, world_id, CAMPAIGNS_READ)).fetchall()
    return [(str(row[0]), str(row[1] or "")) for row in rows]


def _upsert(work: Any, context: Any, world_id: str, targets: Sequence[Mapping[str, Any]]) -> None:
    for target in targets:
        work.connection.execute(
            """
            INSERT INTO omnix_rpg_world_image_targets (
                workspace_id, world_id, target_id, campaign_id, target_type, entity_id, role,
                source_content_hash, status, review_state, suggested_prompt, metadata_jsonb
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'missing', 'pending', %s, %s::jsonb)
            ON CONFLICT (workspace_id, world_id, target_id) DO UPDATE
               SET status = CASE
                       WHEN omnix_rpg_world_image_targets.source_content_hash = EXCLUDED.source_content_hash
                       THEN omnix_rpg_world_image_targets.status
                       WHEN omnix_rpg_world_image_targets.active_asset_id IS NOT NULL THEN 'stale'
                       ELSE 'missing'
                   END,
                   source_content_hash = EXCLUDED.source_content_hash,
                   suggested_prompt = EXCLUDED.suggested_prompt,
                   metadata_jsonb = EXCLUDED.metadata_jsonb,
                   updated_at = CURRENT_TIMESTAMP
            """,
            (context.workspace_id, world_id, str(target["target_id"]), str(target["campaign_id"]),
             str(target["target_type"]), str(target["entity_id"]), str(target["role"]),
             str(target["source_content_hash"]), str(target["suggested_prompt"]),
             json.dumps(dict(target.get("metadata") or {}), sort_keys=True)))


def _listed(work: Any, context: Any, world_id: str) -> list[dict[str, Any]]:
    """The campaigns' targets but the ones their players asked for: painted scenes (``session/title/pictures.py``) and
    the hero's own picture (``session/hero_picture.py``)."""
    rows = work.connection.execute(
        "SELECT target_id, campaign_id, target_type, entity_id, role, source_content_hash, status, review_state, "
        f"suggested_prompt, active_asset_id, latest_job_id, metadata_jsonb, {LATEST_ERROR} FROM omnix_rpg_world_image_targets "
        "WHERE workspace_id = %s AND world_id = %s AND campaign_id IS NOT NULL AND target_type NOT IN ('scene', 'hero') ORDER BY campaign_id, target_id",
        (context.workspace_id, world_id)).fetchall()
    keys = ("target_id", "campaign_id", "target_type", "entity_id", "role", "source_content_hash", "status",
            "review_state", "suggested_prompt", "active_asset_id", "latest_job_id", "metadata", "error")
    return [{**dict(zip(keys, row)), "metadata": dict(row[11] or {}), "error": dict(row[12] or {})} for row in rows]


def read_campaign_image_targets(world_id: str, *, documents: Callable[[str], Any],
                                database: Any | None = None) -> dict[str, Any]:
    """The World Forge's "Met in your campaigns": each of the world's campaigns' targets, brought up to date with
    what their heroes have met and with their jobs. ``documents`` reads a campaign's document by id (the route gives
    the session service's loader)."""
    context = current_tenant()
    with unit_of_work(database) as work:
        world = require_world_writable(work, context, world_id)
        world_own = _world_own(work, context, world_id)
        campaigns = _world_campaigns(work, context, world_id)
        work.rollback()
    desired: list[dict[str, Any]] = []
    for campaign_id, title in campaigns:
        document = documents(campaign_id)
        if isinstance(document, Mapping):
            desired.extend(met_targets(document, campaign_id=campaign_id, campaign_title=title, world_own=world_own,
                                       genre=str(world.get("genre") or "")))
    with unit_of_work(database) as work:
        require_world_writable(work, context, world_id)
        _upsert(work, context, world_id, desired)
        sync_world_image_jobs(work, context, world_id)
        targets = _listed(work, context, world_id)
        work.commit()
    waiting = [row for row in targets if row["status"] in ("missing", "stale", "failed")]
    return {"ok": True, "world_id": world_id, "mode": picture_mode(world), "targets": targets,
            "campaigns": [{"id": campaign_id, "title": title} for campaign_id, title in campaigns],
            "waiting": len(waiting)}


def generate_campaign_images(world_id: str, *, documents: Callable[[str], Any], target_ids: Sequence[str] = (),
                             provider_id: str = "", database: Any | None = None) -> dict[str, Any]:
    """Paint the campaign targets asked for, or every one waiting (missing, out of date or failed) when none is named:
    the World Forge's button (Q-288). The world's image jobs do the painting."""
    from .world_images import generate_world_images

    current = read_campaign_image_targets(world_id, database=database, documents=documents)
    chosen = list(target_ids) or [row["target_id"] for row in current["targets"]
                                  if row["status"] in ("missing", "stale", "failed")]
    if not chosen:
        return {"ok": True, "world_id": world_id, "jobs": []}
    return generate_world_images(world_id, target_ids=chosen, provider_id=provider_id, database=database,
                                 target_reader=lambda *_args, **_kwargs: current)


# --- what play shows -----------------------------------------------------------------------------------------------

def _image_key(row: Mapping[str, Any]) -> str:
    """A ready image's thing key, as play asks for it."""
    metadata = row.get("metadata") if isinstance(row.get("metadata"), Mapping) else {}
    topic = str(metadata.get("topic_id") or "")
    # A campaign's own thing, or a map's paint (maps.md, "Painted maps"): the key it was made under.
    if row.get("campaign_id") or topic in ("surface", "backdrop"):
        return str(metadata.get("key") or "")
    entity_id = str(row.get("entity_id") or "")
    return {"npcs": f"person:{entity_id}", "monsters": f"creature:{entity_id}"}.get(topic, "")


def session_images(document: Mapping[str, Any], *, database: Any | None = None) -> dict[str, Any]:
    """The pictures play shows for a campaign: in a painted world, each ready image by thing (its asset's id); in a
    drawn world, or a campaign with no world, none."""
    manifest = document.get("manifest") if isinstance(document.get("manifest"), Mapping) else {}
    world_id = str(manifest.get("world_id") or "")
    campaign_id = MetaSection.from_document(document).campaign_id
    if not world_id:
        return {"mode": "drawn", "images": {}}
    context = current_tenant()
    with unit_of_work(database) as work:
        world = work.world_scenarios.get_world(context, world_id)
        if picture_mode(world) != "painted":
            work.rollback()
            return {"mode": "drawn", "images": {}}
        rows = work.connection.execute(
            "SELECT campaign_id, entity_id, active_asset_id, metadata_jsonb FROM omnix_rpg_world_image_targets "
            "WHERE workspace_id = %s AND world_id = %s AND (campaign_id IS NULL OR campaign_id = %s) "
            "AND target_type NOT IN ('scene', 'hero') AND status = 'ready' AND review_state = 'approved' "
            "AND active_asset_id IS NOT NULL",
            (context.workspace_id, world_id, campaign_id)).fetchall()
        work.rollback()
    images: dict[str, str] = {}
    for campaign, entity_id, asset_id, metadata in rows:
        key = _image_key({"campaign_id": campaign, "entity_id": entity_id, "metadata": dict(metadata or {})})
        if key and (campaign or key not in images):  # the campaign's own image over the world's
            images[key] = str(asset_id)
    return {"mode": "painted", "images": dict(sorted(images.items()))}


__all__ = ["CAMPAIGNS_READ", "PICTURE_MODES", "generate_campaign_images", "hero_portrait", "met_targets", "picture_mode",
           "read_campaign_image_targets", "session_images", "set_picture_mode"]
