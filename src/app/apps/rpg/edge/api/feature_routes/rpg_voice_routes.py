"""A campaign's voices (evolution roadmap EV-13): its cast, the player's choice of a voice for a speaker, and voices
designed for the world's people (designed-voices.md): asked for by a button, or as people are met when the world's
automatic setting is on.

Reading the cast casts anyone first heard or met since, in the campaign's voice cast (outside its document): no turn,
no model call. Only castable voices are cast automatically; a player who may clone voices may choose any voice in the
library, a guest only the castable ones (``voice_cast.offered_voices``).
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field

from app.apps.rpg.edge.api.web_contracts import documented
from app.apps.rpg.edge.api.web_contracts_voice import RpgSpeechPlanResponse, RpgVoiceCastResponse

_ROUTE_SENTINEL = "_omnix_rpg_voice_routes_registered"


class _CampaignSpeechCache:
    """The campaign's spoken sentences (``omnix_rpg_speech_audio``), for the shared speech service."""

    def __init__(self, database: Any, context: Any, campaign_id: str) -> None:
        self.database, self.context, self.campaign_id = database, context, campaign_id

    def get(self, key: str) -> bytes | None:
        from app.persistence.unit_of_work import unit_of_work

        with unit_of_work(self.database) as work:
            cached = work.rpg_speech_audio.get(self.context, self.campaign_id, key)
            work.commit()
        return cached[0] if cached is not None else None

    def put(self, key: str, *, voice_id: str, audio: bytes) -> None:
        from app.persistence.unit_of_work import unit_of_work

        with unit_of_work(self.database) as work:
            work.rpg_speech_audio.put(self.context, self.campaign_id, key, voice_id=voice_id, audio=audio)
            work.commit()


class RpgSpeechBlock(BaseModel):
    model_config = ConfigDict(extra="forbid")
    speaker_id: str = Field(default="narrator", max_length=200)
    text: str = Field(min_length=1, max_length=8000)


class RpgSpeechSentence(RpgSpeechBlock):
    text: str = Field(min_length=1, max_length=300)  # one sentence of a response (``SENTENCE_MAX_CHARS``), no more


class RpgSpeechPlanBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    blocks: list[RpgSpeechBlock] = Field(min_length=1, max_length=24)
    # Chatter (npc-chatter.md, 7): no plan when speaking it would load or swap an engine.
    only_if_ready: bool = False


class RpgVoiceChoiceBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    voice_id: str = Field(min_length=1, max_length=200)


class RpgVoiceDesignBody(BaseModel):
    """Whose voices to design: the speakers named, or (none named) everyone the Voices panel lists. ``directions``,
    for one voice made again (Q-161), say how it should change; "" clears those kept, and none keeps them."""
    model_config = ConfigDict(extra="forbid")
    speaker_ids: list[str] | None = Field(default=None, max_length=200)
    directions: str | None = Field(default=None, max_length=300)


class RpgVoicePreviousBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    speaker_id: str = Field(min_length=1, max_length=300)


class RpgVoiceAutomaticBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    automatic: bool


def _response(work: Any, context: Any, session_id: str, document: Any) -> dict[str, Any]:
    from app.apps.rpg.session.voice_cast import cast_for, offered_voices
    from app.apps.rpg.session.world_voices import panel

    return {"ok": True, "session_id": session_id, "cast": cast_for(work, context, session_id, document),
            "voices": [{key: row[key] for key in ("voice_id", "name", "description", "castable")}
                       for row in offered_voices(context)],
            "designs": panel(work, context, document)}


def _checked_directions(request_body: RpgVoiceDesignBody) -> None:
    """Directions go with one voice, and never name anyone or ask for a likeness (Q-161)."""
    from app.platform.voice.contracts import voice_directions_problem

    if request_body.directions is None:
        return
    if request_body.speaker_ids is None or len(request_body.speaker_ids) != 1:
        raise HTTPException(status_code=422, detail={"ok": False, "error": "voice_directions_need_one_voice"})
    reason = voice_directions_problem(request_body.directions)
    if reason:
        raise HTTPException(status_code=422, detail={"ok": False, "error": "voice_directions_refused",
                                                      "reason": reason})


def _designable(document: Any, context: Any) -> str:
    """The campaign's world, when this player may design voices for it; else the request is refused."""
    from app.apps.rpg.session.world_voices import may_design, world_of

    if not may_design(context):
        raise HTTPException(status_code=403, detail={"ok": False, "error": "voice_design_not_allowed"})
    world_id = world_of(document)
    if not world_id:
        raise HTTPException(status_code=409, detail={"ok": False, "error": "campaign_has_no_world"})
    return world_id


def register_rpg_voice_routes(router: APIRouter, state) -> None:
    if getattr(state, _ROUTE_SENTINEL, False):
        return
    setattr(state, _ROUTE_SENTINEL, True)

    @router.get("/api/rpg/sessions/{session_id}/voices", tags=["rpg-session"], responses=documented(RpgVoiceCastResponse))
    def rpg_voice_cast(session_id: str) -> dict[str, Any]:
        from app.apps.rpg.session.persistence.session_records import _context, _database, load_session_from_postgres
        from app.persistence.unit_of_work import unit_of_work

        document = load_session_from_postgres(session_id)
        if document is None:
            raise HTTPException(status_code=404, detail={"ok": False, "error": "session_not_found"})
        database = _database()
        with unit_of_work(database) as work:
            payload = _response(work, _context(database), session_id, document)
            work.commit()
        return payload

    @router.post("/api/rpg/sessions/{session_id}/speech-plan", tags=["rpg-session"],
                 responses=documented(RpgSpeechPlanResponse))
    def rpg_speech_plan(session_id: str, request_body: RpgSpeechPlanBody) -> dict[str, Any]:
        """How a final response is spoken: only its shown text, block by block in each speaker's cast voice. With
        ``only_if_ready``, and no engine ready to speak, ``ready`` is false and there is no plan."""
        from app.apps.rpg.session.persistence.session_records import _context, _database, load_session_from_postgres
        from app.apps.rpg.session.voice_cast import cast_for
        from app.persistence.unit_of_work import unit_of_work
        from app.platform.voice.contracts import speech_ready

        document = load_session_from_postgres(session_id)
        if document is None:
            raise HTTPException(status_code=404, detail={"ok": False, "error": "session_not_found"})
        if request_body.only_if_ready and not speech_ready():
            return {"ok": True, "session_id": session_id, "ready": False, "segments": []}
        database = _database()
        with unit_of_work(database) as work:
            cast = cast_for(work, _context(database), session_id, document)
            work.commit()
        return {"ok": True, "session_id": session_id, "ready": True, "segments": _speech_plan(cast, request_body.blocks)}

    @router.post("/api/rpg/sessions/{session_id}/speech-audio", tags=["rpg-session"], response_class=Response)
    def rpg_speech_audio(session_id: str, request_body: RpgSpeechSentence) -> Response:
        """A sentence of a final response in its speaker's cast voice, as PCM16 (``PCM16``): from the campaign's audio
        cache, else streamed from the speech service as it is synthesized and kept once it is whole (EV-13). With the
        speech service down, 503: the text stands, silent."""
        from app.apps.rpg.session.persistence.session_records import _context, _database, load_session_from_postgres
        from app.apps.rpg.session.voice_cast import cast_for
        from app.persistence.unit_of_work import unit_of_work
        from app.platform.voice.contracts import DEFAULT_VOICE, sentence_key, speak_sentence

        document = load_session_from_postgres(session_id)
        if document is None:
            raise HTTPException(status_code=404, detail={"ok": False, "error": "session_not_found"})
        database = _database()
        with unit_of_work(database) as work:
            context = _context(database)
            cast = {row["speaker_id"]: row for row in cast_for(work, context, session_id, document)}
            work.commit()
        row = cast.get(request_body.speaker_id) or cast.get("narrator") or {}
        voice = row.get("voice_id") or DEFAULT_VOICE
        return speak_sentence(request_body.text, voice, sentence_key(request_body.text, voice),
                              _CampaignSpeechCache(database, context, session_id), label=f"rpg session={session_id}")

    @router.put("/api/rpg/sessions/{session_id}/voices/{speaker_id:path}", tags=["rpg-session"],
                responses=documented(RpgVoiceCastResponse))
    def rpg_choose_voice(session_id: str, speaker_id: str, request_body: RpgVoiceChoiceBody) -> dict[str, Any]:
        from app.apps.rpg.session.persistence.session_records import _context, _database, load_session_from_postgres
        from app.apps.rpg.session.voice_cast import choose
        from app.persistence.unit_of_work import unit_of_work

        document = load_session_from_postgres(session_id)
        if document is None:
            raise HTTPException(status_code=404, detail={"ok": False, "error": "session_not_found"})
        database = _database()
        with unit_of_work(database) as work:
            context = _context(database)
            if choose(work, context, session_id, speaker_id, request_body.voice_id, document) is None:
                work.rollback()
                raise HTTPException(status_code=422, detail={"ok": False, "error": "voice_not_castable"})
            payload = _response(work, context, session_id, document)
            work.commit()
        return payload


    @router.post("/api/rpg/sessions/{session_id}/voice-designs", tags=["rpg-session"],
                 responses=documented(RpgVoiceCastResponse))
    def rpg_design_voices(session_id: str, request_body: RpgVoiceDesignBody) -> dict[str, Any]:
        """Design voices for the world's people (Q-154): one speaker, or everyone the Voices panel lists. Each is
        made once, kept for the world and heard in every campaign of it; this campaign hears them once ready."""
        from app.apps.rpg.session.persistence.session_records import _context, _database, load_session_from_postgres
        from app.apps.rpg.session.world_voices import ask, enqueue_describe
        from app.persistence.unit_of_work import unit_of_work

        document = load_session_from_postgres(session_id)
        if document is None:
            raise HTTPException(status_code=404, detail={"ok": False, "error": "session_not_found"})
        database = _database()
        _checked_directions(request_body)
        with unit_of_work(database) as work:
            context = _context(database)
            world_id = _designable(document, context)
            queued = ask(work, context, session_id, document, request_body.speaker_ids,
                         directions=request_body.directions)
            key = work.rpg_world_voices.asked_at(context, world_id) if queued else ""
            payload = _response(work, context, session_id, document)
            work.commit()
        if queued:
            enqueue_describe(world_id, key)
        return payload

    @router.put("/api/rpg/sessions/{session_id}/voice-designs/automatic", tags=["rpg-session"],
                responses=documented(RpgVoiceCastResponse))
    def rpg_voice_designs_automatic(session_id: str, request_body: RpgVoiceAutomaticBody) -> dict[str, Any]:
        """Whether the world's people are given voices as they are met (Q-159); switching it on asks for everyone met
        in this campaign who has none."""
        from app.apps.rpg.session.persistence.session_records import _context, _database, load_session_from_postgres
        from app.apps.rpg.session.world_voices import queue_automatic
        from app.persistence.unit_of_work import unit_of_work

        document = load_session_from_postgres(session_id)
        if document is None:
            raise HTTPException(status_code=404, detail={"ok": False, "error": "session_not_found"})
        database = _database()
        with unit_of_work(database) as work:
            context = _context(database)
            world_id = _designable(document, context)
            work.rpg_world_voices.set_automatic(context, world_id, request_body.automatic)
            work.commit()
        if request_body.automatic:
            queue_automatic(session_id, document, database=database, context=context)
        with unit_of_work(database) as work:
            payload = _response(work, _context(database), session_id, document)
            work.commit()
        return payload


    @router.post("/api/rpg/sessions/{session_id}/voice-designs/previous", tags=["rpg-session"],
                 responses=documented(RpgVoiceCastResponse))
    def rpg_previous_voice(session_id: str, request_body: RpgVoicePreviousBody) -> dict[str, Any]:
        """Go back to a person's previous voice after making it again (Q-162): heard again in every campaign of the
        world, and the newer one dropped. 409 when there is none to go back to."""
        from app.apps.rpg.session.persistence.session_records import _context, _database, load_session_from_postgres
        from app.apps.rpg.session.world_voices import go_back
        from app.persistence.unit_of_work import unit_of_work
        from app.platform.voice.contracts import NoPreviousVoice

        document = load_session_from_postgres(session_id)
        if document is None:
            raise HTTPException(status_code=404, detail={"ok": False, "error": "session_not_found"})
        database = _database()
        with unit_of_work(database) as work:
            world_id = _designable(document, _context(database))
            work.rollback()
        try:
            go_back(world_id, request_body.speaker_id, database=database)
        except NoPreviousVoice as exc:
            raise HTTPException(status_code=409, detail={"ok": False, "error": str(exc)}) from exc
        with unit_of_work(database) as work:
            payload = _response(work, _context(database), session_id, document)
            work.commit()
        return payload


def _speech_plan(cast: list[dict[str, Any]], blocks: list[RpgSpeechBlock]) -> list[dict[str, Any]]:
    """A final response's blocks as they are spoken: each in its speaker's voice (the narrator's for anyone not
    cast), sentence by sentence."""
    from app.platform.voice.contracts import DEFAULT_VOICE, speech_plan

    voices = {row["speaker_id"]: row.get("voice_id") or DEFAULT_VOICE for row in cast}
    return speech_plan(voices, [(block.speaker_id, block.text) for block in blocks],
                       unknown_voice=voices.get("narrator") or DEFAULT_VOICE)


__all__ = ["register_rpg_voice_routes"]
