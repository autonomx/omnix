"""One example of every change of stealth-and-intrigue.md, each with the campaign it applies to, for the owners' test."""
from __future__ import annotations

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce


def intrigue_examples(doc: dict, npc: str) -> list:
    """Looks and false names (stealth-and-intrigue.md, section 16): each writes the ``intrigue`` part."""
    look = "covered:item:hood"
    made = c.GuiseMade(look=look, kind="covered", words="a hooded stranger", items=["item:hood"], hold="success", day=1)
    worn = reduce(doc, [made])[0]
    hidden = reduce(doc, [c.HeroHid(place_id="location:x", band="success", minute=5)])[0]
    told = {"id": f"news:killed:npc:x:{npc}:4", "about": "npc:x", "event": "killed", "day": 4, "to": npc, "due": 5,
            "blamed": False, "guise": {"look": look, "name": "Tam"}}
    sent = reduce(worn, [c.KinNewsSent(records=[told])])[0]
    act = "act:claim"
    seen = reduce(doc, [c.ActCommitted(act_id=act, kind="theft", place_id="location:x", victim_id=npc, day=1, minute=5, decisions=[
        {"npc_id": npc, "decision": "report_later", "due": 60}])])[0]
    case, day = f"inc:{act}", 24 * 60
    hearing = c.HearingSet(law_id="faction:x", place_id="location:x", judge_id=npc, incident_ids=[case], day=2,
                           minute=2 * day)
    waiting = reduce(doc, [hearing])[0]
    opened = c.HearingMoved(move="opened", witnesses={case: [npc]}, day=2, minute=2 * day)
    lied = reduce(waiting, [c.HearingClosed(law_id="faction:x", findings={case: "acquitted"}, lied=[case], day=2)])[0]
    caught = c.CaptiveTaken(npc_id=npc, place_id="location:x", by="way:1", others=["way:2"], ransom=30)
    away = reduce(doc, [caught])[0]
    help_ = c.HelpBrought(npc_id=npc, brings="key", day=1)
    return [
        (caught, doc),
        (c.CaptiveTold(npc_id=npc, told_as="Old Mill"), away),
        (c.CaptiveFreed(npc_id=npc, how="paid", place_id="location:x"), away),
        (c.CaptiveLed(npc_id=npc, by="way:1", place_id="location:x"), doc),
        (c.CaptorsGone(npc_id=npc, gone=["way:1"]), away),
        (c.HelpAsked(npc_id=npc, answer=True, day=1), doc),
        (help_, doc),
        (c.HelpSpent(used=True), reduce(doc, [help_])[0]),
        (hearing, doc),
        (opened, waiting),
        (c.HearingMoved(move="question", who=npc, band="success", points={case: -2}), reduce(waiting, [opened])[0]),
        (c.HearingClosed(law_id="faction:x", findings={case: "lesser"}, day=2), waiting),
        (c.LieFound(incident_id=case), lied),
        (c.DecisionDelayed(act_id=act, npc_id=npc), seen),
        (made, doc),
        (c.GuiseWorn(look=look, name="Tam", minute=5), worn),
        (c.GuiseDropped(look=look), worn),
        (c.HeroHid(place_id="location:x", band="success", minute=5), doc),
        (c.HeroFound(place_id="location:x", by=[npc], reason="seen", day=1), hidden),
        (c.Overheard(pair=f"{npc}|npc:x", place_id="location:x", day=1, won=True), doc),
        (c.GuiseTied(look=look, to="region:aurelia", how="seen", day=1), worn),
        (c.GuiseLooked(npc_id=npc, look=look, seen="fooled", name="Tam", day=1), worn),
        (c.TakenFor(npc_id=npc, look="face", name="Tam", day=1, settlement="region:aurelia"), doc),
        (c.RegardChanged(npc_id=npc, delta=-3, reason="attacked", guise={"look": look, "name": "Tam"}), worn),
        (c.RegardChanged(npc_id=npc, delta=-3, reason="attacked", guise={"look": look}, held=True), worn),
        (c.MemoryNoted(npc_id=npc, memory_id="m:1", kind="saw", subject=look, text="I saw it.", guise={"look": look}, knew=True), worn),
        (c.KinNewsNamed(record_id=told["id"], day=6), sent),
    ]
