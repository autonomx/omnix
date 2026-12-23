"""The words an image of a world is asked for with: a person, a threat, a place, a map."""
from __future__ import annotations

from typing import Any, Iterable, Mapping, Sequence

from app.prompts import prompt_template
from app.apps.rpg.foundation.safe_values import stripped_text

_PROMPT_1 = prompt_template('rpg.worlds_world_images.threat_portrait_prompt', "1", 'Cinematic {v0} RPG threat key art of {v1}. Show one complete, immediately readable threat design in a three-quarter view, with the head or primary sensor cluster and full silhouette clearly separated from the background. Define anatomy, chassis, armour, weapons, movement, damage, and scale directly from this canon: {v2} Depict one controlled threatening action and one visible weakness or functional limitation. Use a simple environment with a single scale cue and minimal out-of-focus background activity. Dramatic rim light, realistic materials, restrained volumetric atmosphere, readable detail. No generic soldier or monster design, no duplicate creatures, no crowded background, no excessive armour unrelated to canon, no extra limbs, malformed anatomy, fused equipment, text, logos, watermarks, or UI.')
_PROMPT_2 = prompt_template('rpg.worlds_world_images.character_portrait_prompt', "1", 'Cinematic {v0} RPG character key art of {v1}, a {v2}. Tight chest-up portrait; head and both shoulders fully inside the frame; face occupying roughly one-third of the image; eye-level camera; three-quarter view; shallow depth of field. Establish one consistent identity from this canonical appearance: {v3} Use an alert, controlled pose that visibly expresses the {v4} tone. Prioritize the face, clothing silhouette, augmentations or signature equipment, and one unique identifying feature. Use a simple environment with only one clear story element and minimal out-of-focus background figures. Realistic materials and skin, dramatic rim light, restrained blue-orange contrast, volumetric atmosphere, intricate but readable detail. No generic model appearance, symmetrical implants unless canonical, excessive armour, bulky exoskeleton, superhero pose, glowing lines covering the face, crowded background, extra limbs or fingers, distorted ears, fused clothing, text, logos, watermarks, UI, or modern photography artifacts.')
_PROMPT_3 = prompt_template('rpg.worlds_world_images.prompt', "1", '{v0}. {v1} World: {v2}. Genre: {v3}. Tone: {v4}. Premium cinematic, poster-quality illustration, dramatic composition, theatrical lighting, volumetric atmosphere, rich colour grading, intricate but readable detail, cohesive art direction. Preserve canonical features and avoid rendered text, logos, watermarks, UI, or modern photography artifacts.')
_PROMPT_4 = prompt_template('rpg.worlds_world_images.character_portrait_prompt_2', "1", 'Cinematic cyberpunk RPG character key art of {v0}, shown in a tight chest-up portrait. His head and both shoulders are fully visible, with his face occupying roughly one-third of the composition. He is a lean, battle-worn covert operative in his early thirties with a narrow angular face, pale olive skin, short dark hair shaved at the sides, grey-green eyes, light stubble, and a thin diagonal scar crossing his right eyebrow. A distinctive matte-titanium augmentation runs from his left temple, around the ear, and down the jaw, built from fitted surgical plates, flexible black synthetic joints, visible mounting seams, and a compact optical-camouflage emitter behind the ear. The augmentation is functional and restrained, not decorative. His left iris contains a subtle mechanical aperture. He wears a weathered asymmetric stealth coat made from matte black technical fabric, with one reinforced ceramic shoulder panel and concealed magnetic fasteners. No bulky armour, excessive pouches, or superhero styling. He turns sharply toward the viewer while touching the camouflage control behind his ear. One edge of his shoulder is partially obscured by physically believable optical distortion, bending rain and background light around his silhouette. His expression is controlled, suspicious, and defiant. Behind him is a simplified cyberpunk maintenance district with one elevated catwalk, large filtration pipes, rain, drifting steam, and a distant corporate searchlight sweeping through the haze. A dismantled surveillance drone on a workbench subtly suggests rebel activity. Keep background figures minimal and out of focus. Eye-level camera, three-quarter facial angle, shallow depth of field, strong cool blue rim light on one side and restrained warm industrial light on the other, realistic skin texture, believable metal and fabric materials, volumetric rain and steam, rich cinematic colour grading, premium poster-quality realistic illustration, intricate but readable detail. Preserve the canonical subtle neural interfaces and faint eye patterns. No text, logos, watermarks, UI, generic fashion-model appearance, symmetrical implants, glowing facial lines, excessive cybernetics, crowded background, distorted anatomy, extra fingers, malformed ears, fused clothing, or modern photography artifacts.')
_PROMPT_5 = prompt_template('rpg.worlds_world_images.prompt_2', "1", "cinematic RPG key art with a striking, poster-quality composition")
_PROMPT_6 = prompt_template('rpg.worlds_world_images.prompt_3', "1", "vertical cinematic key art for a premium RPG poster, with an iconic central composition")
_PROMPT_7 = prompt_template('rpg.worlds_world_images.prompt_4', "1", "widescreen cinematic key art for a premium RPG poster, with a bold focal point and negative space for title treatment")
_PROMPT_8 = prompt_template('rpg.worlds_world_images.prompt_5', "1", "cinematic character key art, shoulders and face visible, expressive pose and dramatic rim lighting")
_PROMPT_9 = prompt_template('rpg.worlds_world_images.prompt_6', "1", "premium collectible RPG inventory icon, dramatically lit with a clean readable silhouette")
_PROMPT_10 = prompt_template('rpg.worlds_world_images.prompt_7', "1", "premium heraldic faction emblem, dramatically lit with a distinct readable silhouette")
_PROMPT_11 = prompt_template('rpg.worlds_world_images.prompt_8', "1", "cinematic establishing shot, sweeping environmental key art with a strong foreground, midground, and background")
_PROMPT_12 = prompt_template('rpg.worlds_world_images.prompt_9', "1", "cinematic environmental key art with a strong focal point, story details, and a sense of scale")
_PROMPT_13 = prompt_template('rpg.worlds_world_images.prompt_10', "1", "cinematic editorial RPG key art with a striking, poster-quality composition")

_IMAGE_PROMPT_VERSION = "world-cinematic-poster-v8"
_MAP_NO_TEXT_CONSTRAINT = (
    "Absolutely no typography or written marks anywhere in the artwork: no place names, labels, "
    "letters, words, numbers, runes, legends, cartouches, compass labels, signage, watermarks, "
    "or UI. Render pure unlabeled pictorial geography; names are supplied only by application overlay markers."
)


def _record(value: Any) -> dict[str, Any]:
    return dict(value) if isinstance(value, Mapping) else {}


def _dossier_section_text(entity: Mapping[str, Any], section_id: str) -> str:
    sections = _record(entity.get("dossier")).get("sections") or ()
    for section_value in sections:
        section = _record(section_value)
        if stripped_text(section.get("id")).casefold() != section_id.casefold():
            continue
        paragraphs = [
            stripped_text(paragraph)
            for paragraph in section.get("paragraphs") or ()
            if stripped_text(paragraph)
        ]
        return " ".join(paragraphs)
    return ""


def _canon_value_text(value: Any) -> str:
    if isinstance(value, Mapping):
        return "; ".join(
            f"{str(key).replace('_', ' ')}: {_canon_value_text(item)}"
            for key, item in value.items()
            if _canon_value_text(item)
        )
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes)):
        return "; ".join(filter(None, (_canon_value_text(item) for item in value)))
    return stripped_text(value)


def _entity_canon_details(
    entity: Mapping[str, Any],
    *,
    target_type: str,
    role: str,
) -> str:
    fields_by_role = {
        "portrait": ("short_summary", "registry_distinction", "appearance", "behaviour", "capabilities", "weaknesses"),
        "icon": ("short_summary", "function", "capability", "limitations", "availability", "cost", "failure_mode"),
        "emblem": ("short_summary", "registry_distinction", "observable_signs", "resources", "current_objective", "internal_divisions"),
        "scene": ("short_summary", "setup", "complications", "outcomes", "observable_evidence", "current_pressure", "current_state"),
        "landscape": ("short_summary", "identity", "boundaries", "landmarks", "dangers", "current_pressure"),
        "cover": ("short_summary", "premise", "objectives", "stakes", "complications", "beats", "rewards"),
        "illustration": (
            "short_summary", "registry_distinction", "capability", "dependency", "failure_mode",
            "values", "customs", "internal_tensions", "observable_effects", "observable_consequences",
            "capabilities", "equipment_ids", "cause", "consequences", "present_day_legacies",
        ),
    }
    sections_by_role = {
        "portrait": ("appearance", "overview", "details"),
        "icon": ("overview", "details"),
        "emblem": ("overview", "details", "connections"),
        "scene": ("situation", "atmosphere", "setting", "overview", "complications"),
        "landscape": ("geography", "identity", "landmarks", "dangers", "overview"),
        "cover": ("overview", "opening", "objectives", "stakes", "complications"),
        "illustration": ("overview", "details", "history", "connections"),
    }
    fragments: list[str] = []
    for field in ("description", "appearance", "sensory_profile", "summary"):
        value = _canon_value_text(entity.get(field))
        if value:
            fragments.append(f"{field.replace('_', ' ')}: {value}")
    for field in fields_by_role.get(role, ("short_summary", "registry_distinction")):
        value = _canon_value_text(entity.get(field))
        if value:
            fragments.append(f"{field.replace('_', ' ')}: {value}")
    for section_id in sections_by_role.get(role, ("overview", "details")):
        value = _dossier_section_text(entity, section_id)
        if value:
            fragments.append(f"{section_id.replace('_', ' ')}: {value}")
    if not fragments:
        fragments.append(f"structured {target_type.replace('_', ' ')} canon")
    return " ".join(fragments)[:1400]


def _threat_portrait_prompt(*, subject: str, genre: str, details: str) -> str:
    return (
        _PROMPT_1.format(v0=(genre), v1=(subject), v2=(details))
    )


def _character_portrait_prompt(
    *,
    subject: str,
    entity: Mapping[str, Any],
    genre: str,
    tone: str,
    details: str,
) -> str:
    subject_key = subject.casefold().replace("’", "'")
    if "kaelen" in subject_key and "voss" in subject_key:
        return (
            _PROMPT_4.format(v0=(subject))
        )

    appearance = _dossier_section_text(entity, "appearance") or details
    role = stripped_text(entity.get("registry_role") or entity.get("kind"), "character")
    return (
        _PROMPT_2.format(v0=(genre), v1=(subject), v2=(role), v3=(appearance), v4=(tone))
    )


def _visual_subject_brief(*, subject: str, details: str, genre: str, role: str) -> str:
    """Turn a canon label into concrete, image-model-friendly art direction."""
    subject_key = subject.casefold()
    genre_key = genre.casefold()
    if "atmospheric filtration" in subject_key or "filtration system" in subject_key:
        return (
            f"Depict {subject} as a colossal life-support machine rising above a polluted "
            "cyberpunk city: towering purification stacks, turbine-sized intake vents, pressure "
            "chambers, industrial ducts, and dense illuminated pipes. Show enormous rotating fans "
            "drawing toxic orange smog inward and blue-white clean vapour venting into the upper "
            "atmosphere, creating shafts of light through the haze. Its dark weathered metal is "
            "heavily reinforced and covered with maintenance platforms, cables, valves, modular "
            "filters, and hacked additions from underground technicians. Add neon indicators, "
            "electrical sparks, steam bursts, wet reflective surfaces, and small augmented rebels "
            "in practical techwear on surrounding catwalks to establish immense scale and corporate "
            "control."
        )

    setting = "cyberpunk" if "cyberpunk" in genre_key else genre
    direction = {
        "icon": (
            "Show the complete object alone in a three-quarter product view with a clean silhouette, believable "
            "materials, visible operating parts, wear, and one small functional effect. Use one neutral supporting "
            "surface and no background characters."
        ),
        "emblem": (
            "Design one bold physical insignia using motifs, materials, damage, hierarchy, and a limited colour "
            "palette derived from the faction canon. Centered, symmetrical overall silhouette, no letters or words."
        ),
        "scene": (
            "Stage one decisive action at its most readable moment. Use a clear foreground subject, one environmental "
            "focal landmark, and a restrained background. Make the conflict, participants, consequence, and location visible."
        ),
        "landscape": (
            "Create one establishing view with a strong foreground anchor, readable geography, signature landmarks, "
            "inhabitants at scale, and visible environmental pressure."
        ),
        "cover": (
            "Build an iconic poster composition around one protagonist or objective, one opposing force, and one "
            "location cue. Make the stakes visually legible without depicting every event."
        ),
        "illustration": (
            "Show one concrete subject or representative figure performing the defining function. Make materials, "
            "mechanism, cultural markers, cost, and consequence visible; keep secondary elements subordinate."
        ),
        "map": "Make the named subject a readable place at map scale, with distinct terrain and landmarks.",
    }.get(role, "Use one unambiguous focal subject with a clear foreground, midground, and background.")
    return f"Depict {subject} as a physically credible {setting} image. {direction} Canon source material: {details}."


def _entity_rows(content: Mapping[str, Any]) -> Iterable[dict[str, Any]]:
    values = content.get("entities")
    if isinstance(values, Sequence) and not isinstance(values, (str, bytes)):
        for value in values:
            if isinstance(value, Mapping):
                yield dict(value)


def _clip(value: Any, maximum: int) -> str:
    text = stripped_text(value)
    return text[:maximum].rstrip() if text else ""


def _is_cyberpunk(genre: Any) -> bool:
    """Keep map art aligned with the world family, not a fantasy-atlas default."""
    normalized = stripped_text(genre).casefold().replace("_", " ").replace("-", " ")
    return "cyberpunk" in normalized or "corporate dystopia" in normalized


def _map_format_hint(genre: Any) -> str:
    if _is_cyberpunk(genre):
        return (
            "premium illustrated cyberpunk city atlas, viewed from a high oblique top-down angle; "
            "a dense vertical megacity with layered expressways, elevated rail, corporate arcologies, "
            "stacked districts, industrial pipes, flood barriers, utility infrastructure, and pools of neon "
            "light reflected on rain-dark surfaces. Make class divisions and surveillance infrastructure visible "
            "in the urban layout; avoid medieval, pastoral, village, parchment, and fantasy-town architecture; "
            + _MAP_NO_TEXT_CONSTRAINT
        )
    return (
        "premium illustrated top-down RPG atlas with cinematic colour grading, legible terrain, "
        "landmarks, and travel routes; " + _MAP_NO_TEXT_CONSTRAINT
    )


def _map_blueprint_direction(blueprints: Sequence[Mapping[str, Any]]) -> str:
    """Extract human-authored spatial direction without dumping blueprint internals into a prompt."""
    useful_keys = (
        "description", "summary", "layout", "districts", "zones", "landmarks",
        "features", "terrain", "routes", "connections", "constraints", "environment",
    )
    fragments: list[str] = []
    for blueprint in blueprints:
        document = _record(blueprint.get("document"))
        values = [
            f"{key.replace('_', ' ')}: {_canon_value_text(document[key])}"
            for key in useful_keys
            if _canon_value_text(document.get(key))
        ]
        if values:
            fragments.append("; ".join(values))
    return _clip(" ".join(fragments), 1400)


def _map_canon_direction(
    *,
    world: Mapping[str, Any],
    blueprints: Sequence[Mapping[str, Any]],
) -> str:
    """Give map art the setting's own visual premise before applying genre fallback guidance."""
    world_description = _clip(world.get("description"), 1000)
    blueprint_direction = _map_blueprint_direction(blueprints)
    fragments = [
        "Use this authored world canon as the primary visual direction; do not substitute a generic genre setting.",
    ]
    if world_description:
        fragments.append(f"World premise: {world_description}")
    if blueprint_direction:
        fragments.append(f"Authored map layout and landmark constraints: {blueprint_direction}")
    return " ".join(fragments)


def _location_details(entity: Mapping[str, Any]) -> str:
    dossier = _record(entity.get("dossier"))
    metadata = _record(entity.get("metadata"))
    metadata_dossier = _record(metadata.get("dossier"))
    for value in (
        entity.get("description"),
        entity.get("short_summary"),
        entity.get("summary"),
        entity.get("sensory_profile"),
        dossier.get("description"),
        dossier.get("sensory_profile"),
        metadata.get("description"),
        metadata.get("summary"),
        metadata_dossier.get("description"),
        _dossier_section_text(entity, "overview"),
        _dossier_section_text(entity, "details"),
        _dossier_section_text(entity, "setting"),
    ):
        if stripped_text(value):
            return _clip(value, 520)
    return ""


def _location_landmark(entity: Mapping[str, Any], *, genre: Any = "") -> dict[str, str]:
    """Turn a semantic location into a visual instruction for regional map art."""
    name = stripped_text(entity.get("name") or entity.get("title"), "Unnamed location")
    explicit_type = stripped_text(
        entity.get("location_type")
        or entity.get("subtype")
        or entity.get("category")
        or entity.get("type")
    )
    details = _location_details(entity)
    cues = " ".join((name, explicit_type, details)).lower()
    is_vertical_structure = any(
        keyword in cues
        for keyword in (
            "tower", "stack", "spire", "arcology", "high-rise", "highrise", "skyscraper",
            "building", "complex", "clinic", "laboratory", "lab", "dormitory", "residence",
        )
    )
    landmark_by_cue = (
        (("town", "city", "village", "settlement", "market", "port"), "a compact settlement with streets, roofs, and a clear civic centre"),
        (("castle", "fortress", "keep", "citadel", "gate", "watchtower"), "a fortified stronghold with walls and towers"),
        (("mountain", "peak", "pass", "ridge", "highland"), "a dramatic mountain landmark with a visible pass or ridge"),
        (("forest", "wood", "grove", "jungle"), "a dense forest landmark with a distinctive canopy"),
        (("river", "lake", "waterfall", "coast", "harbor", "harbour"), "a prominent waterway or shoreline landmark"),
        (("ruin", "temple", "shrine", "monastery"), "ancient ruins or a sacred complex"),
        (("mine", "quarry", "cavern", "cave"), "a mine or cave entrance set into the terrain"),
        (("swamp", "marsh", "bog"), "a winding wetland with dark pools and reed beds"),
        (("desert", "dune", "wasteland"), "a desert landmark with dunes or weathered stone"),
        (("bridge", "crossroads", "road", "trail"), "a travel landmark with a visible bridge, crossroads, or route"),
    )
    if _is_cyberpunk(genre):
        cyberpunk_landmarks = (
            (
                ("spire", "arcology", "tower", "corporate", "executive"),
                "a towering corporate arcology or needle-like megastructure with stacked skybridges and controlled access",
            ),
            (
                ("market", "bazaar", "settlement", "town", "city", "district", "quarter"),
                "a dense multi-level urban district with neon market lanes, stacked housing, service alleys, elevated transit, and utility conduits",
            ),
            (
                ("port", "harbor", "harbour", "waterfront", "dock"),
                "a floodlit industrial waterfront with container stacks, seawalls, cargo cranes, and elevated freight routes",
            ),
            (
                ("factory", "forge", "plant", "filtration", "industrial"),
                "a heavy industrial complex of processing towers, pipe forests, cooling stacks, and maintenance catwalks",
            ),
            (
                ("slum", "under", "undercity", "sublevel"),
                "a crowded undercity of improvised stacked dwellings beneath transit decks, saturated with cables, vents, and scavenged lighting",
            ),
        )
        visual = next(
            (description for keywords, description in cyberpunk_landmarks if any(keyword in cues for keyword in keywords)),
            "a distinct cyberpunk urban landmark integrated into dense vertical infrastructure",
        )
    else:
        visual = next(
            (description for keywords, description in landmark_by_cue if any(keyword in cues for keyword in keywords)),
            "a distinct regional landmark that reflects its canonical setting",
        )
    return {
        "name": name,
        "visual": visual,
        "details": details,
        "map_scope": "vertical_interior" if is_vertical_structure else "district",
    }


def _map_locations(detail: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Merge lightweight topic rows with canonical locations for map-art direction."""
    entities: dict[str, dict[str, Any]] = {}

    def merge(entity_id: Any, entity: Mapping[str, Any]) -> None:
        identifier = stripped_text(entity_id)
        if identifier:
            entities[identifier] = {"id": identifier, **entities.get(identifier, {}), **dict(entity)}

    for topic in detail.get("topics") or ():
        topic = _record(topic)
        if stripped_text(topic.get("topic_id")) not in {"locations", "places", "regions", "points_of_interest"}:
            continue
        for entity in _entity_rows(_record(topic.get("content"))):
            merge(entity.get("id") or entity.get("entity_id"), entity)

    revisions = detail.get("revisions") or ()
    revision = _record(revisions[0]) if revisions else {}
    document = _record(revision.get("document"))
    topology_locations = {
        stripped_text(location)
        for location in _record(document.get("topology")).get("locations") or ()
        if stripped_text(location)
    }
    for source in (
        _record(_record(document.get("entity_manifest")).get("entities")),
        _record(_record(document.get("canon")).get("entities")),
    ):
        for entity_id, raw_entity in source.items():
            entity = _record(raw_entity)
            if (
                entity_id in entities
                or entity_id in topology_locations
                or stripped_text(entity.get("kind")).lower() == "location"
            ):
                merge(entity_id, entity)
    return list(entities.values())


def _prompt(
    *,
    world: Mapping[str, Any],
    target_type: str,
    role: str,
    entity: Mapping[str, Any] | None = None,
) -> str:
    title = stripped_text(world.get("title"), "Fantasy World")
    genre = stripped_text(world.get("genre"), "fantasy").replace("_", " ")
    tone = stripped_text(world.get("tone"), "heroic adventure")
    if entity is None:
        subject = title
        details = stripped_text(world.get("description"), "a reusable campaign setting")
    else:
        subject = stripped_text(entity.get("name") or entity.get("title"), "World entity")
        details = _entity_canon_details(
            entity,
            target_type=target_type,
            role=role,
        )
    character_kinds = {"actor", "character", "npc", "person"}
    entity_kind = stripped_text(entity.get("kind") if entity else None, target_type).casefold()
    if role == "portrait" and entity is not None and entity_kind in character_kinds:
        return _character_portrait_prompt(
            subject=subject,
            entity=entity,
            genre=genre,
            tone=tone,
            details=details,
        )
    if role == "portrait" and entity is not None:
        return _threat_portrait_prompt(subject=subject, genre=genre, details=details)
    format_hint = {
        "cover": _PROMPT_6.text,
        "banner": _PROMPT_7.text,
        "portrait": _PROMPT_8.text,
        "icon": _PROMPT_9.text,
        "emblem": _PROMPT_10.text,
        "landscape": _PROMPT_11.text,
        "map": _map_format_hint(genre),
        "scene": _PROMPT_12.text,
        "illustration": _PROMPT_13.text,
    }.get(role, _PROMPT_5.text)
    visual_brief = _visual_subject_brief(
        subject=subject,
        details=details,
        genre=genre,
        role=role,
    )
    return (
        _PROMPT_3.format(v0=(format_hint), v1=(visual_brief), v2=(title), v3=(genre), v4=(tone))
    )
