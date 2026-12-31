"""Portable, checksummed archives for reusable RPG worlds and their assets."""
from __future__ import annotations

import hashlib
import io
import json
import re
import zipfile
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import PurePosixPath
from typing import Any, Iterable, Mapping

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .find_checks import uses_finds
from .fight_checks import uses_fight_tactics
from .intrigue_checks import uses_intrigue
from .leisure_checks import uses_leisure
from .music_checks import MUSIC_EXTENSION, MUSIC_MIME, MUSIC_TYPE, bundle_problem, uses_music
from .nature_checks import uses_nature
from .profession_checks import uses_professions

WORLD_BUNDLE_FORMAT = "omnix_rpg_world_bundle"
# Version 2 (evolution roadmap EV-2): a world's play sections may hold its level budgets; a version 1 bundle, made
# before, imports as it is and plays from the derived budgets.
# Version 3 (real-people.md): its people may have profiles, its facts weights, its quests' ways marks, and its places
# a watch; a world that uses none of them still exports as version 2, which older installs read.
# Version 4 (action-points.md, 3): its things may name what they cost in points and how often a turn holds them, and
# its creatures their attacks; an older install refuses it, rather than dropping what it doesn't know.
# Version 5 (conduct-and-character.md, 8): a quest's ways may be open to one conduct alone, and a world may have its own
# scale for it. An older install would open such a way to everyone. And (powers.md, 15) it may have sources of powers,
# abilities that are powers, creatures and people who use them, and creatures that stand in their own way to a kind of
# harm; people who teach powers and writings that hold them, devices that hold uses, laws and polities against a source,
# and wards on its places. And (professions.md, 11) recipes, special materials,
# yields, finds and words for the trades, and people and writings that teach a making. All came in before any release
# read version 5.
# Version 6 (perks-and-styles.md, 7): its growth tree may have perks and styles, and up to 14 abilities on a path. An
# older install would drop the first two without a word, and refuse a longer path without saying why. And
# (leisure.md, 6) games of its own, and contests at its festivals, which an older install would drop. Both came in
# before any release read version 6.
# Version 7 (living-nature.md, 9): its creatures may have grounds for a season, or follow another's. An older install
# would drop them without a word.
# Version 8 (finds-and-old-stories.md, 10): a world may have texts, things and walls that can be read, old stories, rooms
# somebody left, and places of its author's that are hidden until they are found. An older install would show a hidden
# place on its map, and a letter without its words.
# Version 9 (music.md, 3): a world may carry its own music, as MP3s beside its images. An older install knows no sound.
WORLD_BUNDLE_VERSION = 9
SUPPORTED_WORLD_BUNDLE_VERSIONS = frozenset({1, 2, 3, 4, 5, 6, 7, 8, 9})
_OF_POWERS = frozenset({"power_user", "harm_kinds", "harm", "distrusts", "teaches_powers", "device_uses", "wards"})
_OLD_PATH_ABILITIES = 8  # the most a path could have before version 6
_WAY_MARKS = frozenset({"needs", "weight", "arranged", "sent_by", "gives", "price", "concerns", "conduct"})
WORLD_BUNDLE_DATA_PATH = "world.json"
WORLD_BUNDLE_MANIFEST_PATH = "manifest.json"
MAX_WORLD_BUNDLE_BYTES = 512 * 1024 * 1024
MAX_WORLD_BUNDLE_FILE_BYTES = 128 * 1024 * 1024
MAX_WORLD_BUNDLE_ENTRIES = 2_000
MAX_WORLD_BUNDLE_ASSETS = 1_000
# World metadata keys a client's metadata edit never sets: import and adoption write the first two, and the
# play-sections editor its draft (play_section_authoring, RQ-4.1).
# The import's and adoption's records, the author's play sections, and the inventions approved from the review queue
# (EV-0 part 2: written only by a review decision), and the map atlas and its proposal (docs/rpg/design/maps.md:
# written only by the atlas's own routes).
# The author's own stories (docs/rpg/design/director-quests.md) and main story (main-story.md): written only by the
# Stories page's routes. Its music (docs/rpg/design/music.md): written only by the music routes.
RESERVED_WORLD_METADATA_KEYS = frozenset({"world_bundle_import", "world_adoption", "play_sections",
                                          "lore_review_approved", "map_atlas", "map_atlas_proposal",
                                          "director_stories", "main_story", "progression_tree",
                                          "progression_tree_proposal", "names_prices",
                                          "forged_old_stories", "forged_rewards", "music"})

_IMAGE_MIME_EXTENSIONS = {
    "image/gif": ".gif",
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/svg+xml": ".svg",
    "image/webp": ".webp",
}
_ASSET_REFERENCE_KEYS = {
    "asset_id",
    "asset_ids",
    "image_asset_id",
    "image_asset_ids",
    "background_asset_id",
    "portrait_asset_id",
    "scene_asset_id",
    "thumbnail_asset_id",
}
_SAFE_SEGMENT_RE = re.compile(r"[^a-zA-Z0-9._-]+")


class FrozenBundleModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class WorldBundleAsset(FrozenBundleModel):
    asset_id: str = Field(min_length=1)
    archive_path: str = Field(min_length=1)
    module: str = Field(min_length=1)
    asset_type: str = "image"
    mime_type: str = Field(min_length=1)
    byte_size: int = Field(ge=1)
    checksum_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    source_job_id: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    compat: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_asset(self) -> "WorldBundleAsset":
        if self.asset_type not in ("image", MUSIC_TYPE):
            raise ValueError("world_bundle_asset_type_unsupported")
        if self.mime_type.lower() not in (_IMAGE_MIME_EXTENSIONS if self.asset_type == "image" else {MUSIC_MIME}):
            raise ValueError("world_bundle_asset_mime_unsupported")
        _require_safe_archive_path(self.archive_path)
        return self


class WorldBundleManifest(FrozenBundleModel):
    format: str = WORLD_BUNDLE_FORMAT
    version: int = WORLD_BUNDLE_VERSION
    exported_at: str
    source_world_id: str = Field(min_length=1)
    data_path: str = WORLD_BUNDLE_DATA_PATH
    data_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    assets: tuple[WorldBundleAsset, ...] = ()

    @model_validator(mode="after")
    def validate_manifest(self) -> "WorldBundleManifest":
        if self.format != WORLD_BUNDLE_FORMAT or self.version not in SUPPORTED_WORLD_BUNDLE_VERSIONS:
            raise ValueError("world_bundle_version_unsupported")
        if self.data_path != WORLD_BUNDLE_DATA_PATH:
            raise ValueError("world_bundle_data_path_invalid")
        if len(self.assets) > MAX_WORLD_BUNDLE_ASSETS:
            raise ValueError("world_bundle_asset_limit_exceeded")
        ids = [asset.asset_id for asset in self.assets]
        paths = [asset.archive_path for asset in self.assets]
        if len(ids) != len(set(ids)):
            raise ValueError("world_bundle_duplicate_asset_id")
        if len(paths) != len(set(paths)):
            raise ValueError("world_bundle_duplicate_asset_path")
        return self


class WorldBundlePayload(FrozenBundleModel):
    world: dict[str, Any]
    topics: tuple[dict[str, Any], ...] = ()
    topic_history: tuple[dict[str, Any], ...] = ()
    generation_runs: tuple[dict[str, Any], ...] = ()
    map_blueprints: tuple[dict[str, Any], ...] = ()
    world_revisions: tuple[dict[str, Any], ...] = ()
    map_definitions: tuple[dict[str, Any], ...] = ()
    world_releases: tuple[dict[str, Any], ...] = ()
    scenarios: tuple[dict[str, Any], ...] = ()
    scenario_revisions: tuple[dict[str, Any], ...] = ()


@dataclass(frozen=True)
class WorldBundleArchive:
    filename: str
    content: bytes
    manifest: WorldBundleManifest


@dataclass(frozen=True)
class ParsedWorldBundle:
    manifest: WorldBundleManifest
    payload: WorldBundlePayload
    asset_bytes: dict[str, bytes]
    bundle_sha256: str


def utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def canonical_json_bytes(value: Any) -> bytes:
    if isinstance(value, BaseModel):
        value = value.model_dump(mode="json")
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")


def sha256_hex(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def safe_bundle_segment(value: str) -> str:
    normalized = _SAFE_SEGMENT_RE.sub("-", str(value).strip()).strip("-._")
    return normalized or "world"


def asset_extension(mime_type: str) -> str:
    try:
        return {**_IMAGE_MIME_EXTENSIONS, MUSIC_MIME: MUSIC_EXTENSION}[mime_type.lower()]
    except KeyError as exc:
        raise ValueError(f"world_bundle_asset_mime_unsupported:{mime_type}") from exc


def asset_archive_path(asset_id: str, mime_type: str) -> str:
    return f"assets/{safe_bundle_segment(asset_id)}{asset_extension(mime_type)}"


def discover_image_asset_ids(*values: Any) -> set[str]:
    discovered: set[str] = set()

    def visit(value: Any, key: str = "") -> None:
        if isinstance(value, Mapping):
            for child_key, child in value.items():
                visit(child, str(child_key).lower())
            return
        if isinstance(value, (list, tuple, set)):
            for child in value:
                visit(child, key)
            return
        if not isinstance(value, str):
            return
        if (
            key in _ASSET_REFERENCE_KEYS
            or key.endswith("_asset_id")
            or key.endswith("_asset_ids")
        ) and value.strip():
            discovered.add(value.strip())
            return
        for match in re.findall(r"(?:image:)[a-zA-Z0-9:._/-]+", value):
            discovered.add(match.rstrip(".,);]"))

    for root in values:
        visit(root)
    return discovered


def replace_identifiers(value: Any, replacements: Mapping[str, str]) -> Any:
    ordered = sorted(
        ((str(source), str(target)) for source, target in replacements.items() if source != target),
        key=lambda item: len(item[0]),
        reverse=True,
    )
    if isinstance(value, Mapping):
        return {
            replace_identifiers(key, replacements): replace_identifiers(child, replacements)
            for key, child in value.items()
        }
    if isinstance(value, list):
        return [replace_identifiers(child, replacements) for child in value]
    if isinstance(value, tuple):
        return tuple(replace_identifiers(child, replacements) for child in value)
    if isinstance(value, str):
        result = value
        for source, target in ordered:
            result = result.replace(source, target)
        return result
    return value


def bundle_version(data: Any) -> int:
    """The oldest bundle version that holds the world (its exported data, as JSON): 9 when it has music of its own
    (music.md, 3); 8 when it has anything to read, an old story, a room somebody left or a hidden place (finds-and-old-stories.md, 10); 7 when it says anything of its living
    nature (living-nature.md, 9); 6 when its growth tree has perks,
    styles or a path of more than eight abilities (perks-and-styles.md, 7), or it has games of its own or a festival's
    contest (leisure.md, 6); 5 when a quest's way or the world
    itself has a conduct, or a fact changes who someone is (conduct-and-character.md), or it uses powers anywhere
    (powers.md), or its things, places, watch, people or quests use what stealth and intrigue reads
    (stealth-and-intrigue.md, 17), or its author wrote of its buildings and works (building-and-places.md, 12), or it has
    recipes, special materials, yields, finds or words for trades of its own, or somebody or something that teaches a
    making (professions.md, 11), or its creatures or people say how they fight on the squares (fight-tactics.md, 13);
    4 when it names a price in points,
    a creature's attacks, a limit a turn, or has the mark that it names them (action-points.md, 3), or names or sells
    ammunition (ammunition.md); 3 when it uses the
    real people's fields anywhere (a person's profile, a fact's weight or concerns, a quest way's marks, a watch); else
    2."""
    if uses_music(data):
        return 9
    if uses_finds(data):
        return 8
    if uses_nature(data):
        return 7
    if _uses_perks(data) or uses_leisure(data):
        return 6
    if (_has_conduct(data) or _uses_powers(data) or uses_intrigue(data) or _has_place_works(data)
            or uses_professions(data) or uses_fight_tactics(data)):
        return 5
    return 4 if _names_points(data) else 3 if _uses_real_people(data) else 2


def _uses_perks(value: Any) -> bool:
    if isinstance(value, list):
        return any(_uses_perks(row) for row in value)
    if not isinstance(value, Mapping):
        return False
    if "ability_id" in value and any(value.get(key) for key in ("keeps", "style", "mastery")):
        return True
    if "skill_id" in value and value.get("styles"):
        return True
    rows = value.get("abilities")
    if isinstance(rows, list):
        paths = Counter(str(row.get("path_id")) for row in rows if isinstance(row, Mapping) and row.get("ability_id"))
        if any(count > _OLD_PATH_ABILITIES for count in paths.values()):
            return True
    return any(_uses_perks(row) for row in value.values() if isinstance(row, (list, Mapping)))


def _uses_powers(value: Any) -> bool:
    if isinstance(value, list):
        return any(_uses_powers(row) for row in value)
    if not isinstance(value, Mapping):
        return False
    # An ability that is a power names its source as "power"; a tree's pools have a row by the same key, a mapping.
    if any(value.get(key) for key in _OF_POWERS) or "ability_id" in value and value.get("power"):
        return True
    if isinstance(value.get("forbids"), list) and value["forbids"]:  # a watch's law; a quest's is a mapping of facts
        return True
    rows = value.get("powers")  # a tree's sources or a creature's powers; a world's lore may have a chapter by the name
    if isinstance(rows, list) and any(isinstance(row, Mapping) and {"source", "power"} & set(row) for row in rows):
        return True
    return any(_uses_powers(row) for row in value.values() if isinstance(row, (list, Mapping)))


def _has_place_works(value: Any) -> bool:
    """Whether an author wrote of the world's buildings and works (building-and-places.md, section 12)."""
    if isinstance(value, list):
        return any(_has_place_works(row) for row in value)
    if not isinstance(value, Mapping):
        return False
    if isinstance(value.get("place_works"), Mapping) and value["place_works"]:
        return True
    return any(_has_place_works(row) for row in value.values() if isinstance(row, (list, Mapping)))


def _has_conduct(value: Any) -> bool:
    """Whether a way is marked with a conduct (``{"mercy": "merciful"}``), the world has a scale of its own for it
    (``counts``), or a fact's effect changes who someone is (``character``)."""
    if isinstance(value, list):
        return any(_has_conduct(row) for row in value)
    if not isinstance(value, Mapping):
        return False
    conduct = value.get("conduct")
    if isinstance(conduct, Mapping) and set(conduct) & {"mercy", "honesty", "generosity", "loyalty", "counts"}:
        return True
    character = value.get("character")
    if isinstance(character, Mapping) and character.get("npc") and (character.get("trait") or character.get("leaning")):
        return True
    return any(_has_conduct(row) for row in value.values() if isinstance(row, (list, Mapping)))


def _names_points(value: Any) -> bool:
    if isinstance(value, list):
        return any(_names_points(row) for row in value)
    if not isinstance(value, Mapping):
        return False
    points = value.get("points")  # a whole number: a map's or a story's ``points`` are lists
    if isinstance(points, int) and not isinstance(points, bool):
        return True
    if value.get("names_prices") is True or {"a_turn", "action_points", "ammunition", "holds", "reload"} & set(value):
        return True
    if str(value.get("item_id") or "").startswith("ammo:"):
        return True
    properties = value.get("properties")  # a piece that gives points, or a drug or an ability that does
    if (isinstance(properties, list) and "points" in properties or value.get("effect") == "boost:points"
            or value.get("op") == "quicken"):
        return True
    return any(_names_points(row) for row in value.values() if isinstance(row, (list, Mapping)))


def _uses_real_people(value: Any) -> bool:
    if isinstance(value, list):
        return any(_uses_real_people(row) for row in value)
    if not isinstance(value, Mapping):
        return False
    keys = set(value)
    if isinstance(value.get("profile"), Mapping) and "temperament" in value["profile"]:
        return True
    if isinstance(value.get("watch"), list) and value["watch"]:
        return True
    if "fact_id" in keys and keys & {"weight", "concerns"}:
        return True
    if keys & {"all_of", "any_of", "conditions"} and keys & _WAY_MARKS:
        return True
    return any(_uses_real_people(row) for row in value.values() if isinstance(row, (list, Mapping)))


def build_world_bundle_archive(
    payload: WorldBundlePayload,
    assets: Iterable[tuple[WorldBundleAsset, bytes]],
    *,
    exported_at: str | None = None,
) -> WorldBundleArchive:
    payload_bytes = canonical_json_bytes(payload)
    asset_rows = sorted(list(assets), key=lambda item: item[0].asset_id)
    for asset, content in asset_rows:
        if len(content) != asset.byte_size or sha256_hex(content) != asset.checksum_sha256:
            raise ValueError(f"world_bundle_asset_checksum_mismatch:{asset.asset_id}")
    manifest = WorldBundleManifest(
        version=bundle_version(json.loads(payload_bytes)),
        exported_at=exported_at or utcnow_iso(),
        source_world_id=str(payload.world.get("id") or ""),
        data_sha256=sha256_hex(payload_bytes),
        assets=tuple(asset for asset, _ in asset_rows),
    )
    # Every entry is stamped with the export's time, not the clock's: the same world exported at the same time is
    # the same archive, byte for byte (a built-in world's committed bundle is checked against its source).
    stamp = datetime.fromisoformat(manifest.exported_at.replace("Z", "+00:00")).astimezone(timezone.utc)
    date_time = (max(1980, stamp.year), stamp.month, stamp.day, stamp.hour, stamp.minute, stamp.second)
    output = io.BytesIO()
    with zipfile.ZipFile(output, mode="w", compression=zipfile.ZIP_DEFLATED) as archive:
        entries = [(WORLD_BUNDLE_MANIFEST_PATH, canonical_json_bytes(manifest)), (WORLD_BUNDLE_DATA_PATH, payload_bytes),
                   *((asset.archive_path, content) for asset, content in asset_rows)]
        for path, content in entries:
            info = zipfile.ZipInfo(path, date_time=date_time)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, content)
    content = output.getvalue()
    if len(content) > MAX_WORLD_BUNDLE_BYTES:
        raise ValueError("world_bundle_size_limit_exceeded")
    filename = f"{safe_bundle_segment(manifest.source_world_id)}.omnix-world.zip"
    return WorldBundleArchive(filename=filename, content=content, manifest=manifest)


def parse_world_bundle_archive(content: bytes) -> ParsedWorldBundle:
    if not content or len(content) > MAX_WORLD_BUNDLE_BYTES:
        raise ValueError("world_bundle_size_limit_exceeded")
    try:
        archive = zipfile.ZipFile(io.BytesIO(content), mode="r")
    except zipfile.BadZipFile as exc:
        raise ValueError("world_bundle_zip_invalid") from exc
    with archive:
        infos = archive.infolist()
        if len(infos) > MAX_WORLD_BUNDLE_ENTRIES:
            raise ValueError("world_bundle_entry_limit_exceeded")
        by_name = {info.filename: info for info in infos}
        if WORLD_BUNDLE_MANIFEST_PATH not in by_name or WORLD_BUNDLE_DATA_PATH not in by_name:
            raise ValueError("world_bundle_required_entry_missing")
        total_uncompressed = 0
        for info in infos:
            _require_safe_archive_path(info.filename)
            if info.file_size > MAX_WORLD_BUNDLE_FILE_BYTES:
                raise ValueError(f"world_bundle_entry_too_large:{info.filename}")
            total_uncompressed += info.file_size
        if total_uncompressed > MAX_WORLD_BUNDLE_BYTES:
            raise ValueError("world_bundle_uncompressed_size_limit_exceeded")
        manifest = WorldBundleManifest.model_validate_json(
            archive.read(WORLD_BUNDLE_MANIFEST_PATH)
        )
        payload_bytes = archive.read(manifest.data_path)
        if sha256_hex(payload_bytes) != manifest.data_sha256:
            raise ValueError("world_bundle_data_checksum_mismatch")
        payload = WorldBundlePayload.model_validate_json(payload_bytes)
        if str(payload.world.get("id") or "") != manifest.source_world_id:
            raise ValueError("world_bundle_source_world_mismatch")
        asset_bytes: dict[str, bytes] = {}
        for asset in manifest.assets:
            if asset.archive_path not in by_name:
                raise ValueError(f"world_bundle_asset_missing:{asset.asset_id}")
            data = archive.read(asset.archive_path)
            if len(data) != asset.byte_size or sha256_hex(data) != asset.checksum_sha256:
                raise ValueError(f"world_bundle_asset_checksum_mismatch:{asset.asset_id}")
            asset_bytes[asset.asset_id] = data
        sounds = {asset.asset_id: asset_bytes[asset.asset_id] for asset in manifest.assets if asset.asset_type == MUSIC_TYPE}
        if problem := bundle_problem(payload.world.get("metadata"), sounds):
            raise ValueError(f"world_bundle_music_invalid:{problem}")
    return ParsedWorldBundle(
        manifest=manifest,
        payload=payload,
        asset_bytes=asset_bytes,
        bundle_sha256=sha256_hex(content),
    )


def _require_safe_archive_path(value: str) -> None:
    path = PurePosixPath(str(value))
    if path.is_absolute() or ".." in path.parts or not path.parts:
        raise ValueError(f"world_bundle_archive_path_invalid:{value}")
