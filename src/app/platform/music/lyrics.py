"""Lyrics as lines, and what an edit does to them, to their times and to the marked regions (plan, section 6).

Lyrics are typed and sent as text with ``[Section]`` tags. A version stores them as lines with IDs, so that an edit can
say which lines it replaces.
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Sequence

from .contracts import LineTime, LyricLine, Region

_TAG = re.compile(r"^\[(?P<name>[^\[\]]{1,80})\]\s*(?P<rest>.*)$")

Range = tuple[int, int]


def parse(text: str, prefix: str) -> list[LyricLine]:
    """The lines of a lyrics text. IDs are ``prefix`` and a number, so the same text gives the same lines."""
    lines: list[LyricLine] = []
    section = ""
    for raw in text.replace("\r\n", "\n").split("\n"):
        line = raw.strip()
        tag = _TAG.match(line)
        if tag:
            section, line = tag["name"].strip(), tag["rest"].strip()
        if line:
            lines.append(LyricLine(id=f"{prefix}-{len(lines) + 1}", section=section, text=line))
    return lines


def render(lines: Iterable[LyricLine]) -> str:
    """The text sent to an engine and shown in the lyrics box. Sung lines keep their order, so line n of the engine's
    times is line n here."""
    parts: list[str] = []
    section = ""
    for line in lines:
        if line.section != section:
            section = line.section
            if parts:
                parts.append("")
            if section:
                parts.append(f"[{section}]")
        parts.append(line.text)
    return "\n".join(parts)


def timed_text(lines: Iterable[LyricLine], sample_rate: int) -> str:
    """Timed lyrics in LRC form, for the lines whose times a person marked or confirmed."""
    out: list[str] = []
    for line in lines:
        if line.start_sample is None or line.time_source not in ("hand", "confirmed"):
            continue
        hundredths = round(line.start_sample * 100 / sample_rate)
        out.append(f"[{hundredths // 6000:02d}:{hundredths // 100 % 60:02d}.{hundredths % 100:02d}]{line.text}")
    return "\n".join(out)


def _overlap(start: int, end: int, span: Range) -> int:
    return max(0, min(end, span[1]) - max(start, span[0]))


def lines_in(lines: Iterable[LyricLine], span: Range) -> list[str]:
    """The timed lines of which at least half lies inside the range."""
    return [
        line.id for line in lines
        if line.start_sample is not None and line.end_sample is not None
        and 2 * _overlap(line.start_sample, line.end_sample, span) >= max(1, line.end_sample - line.start_sample)
    ]


def _untimed(line: LyricLine) -> LyricLine:
    return line.model_copy(update={"start_sample": None, "end_sample": None, "time_source": ""})


def _moved(line: LyricLine, shift: int, length: int) -> LyricLine:
    """The line's times moved, and cut to the new version; a line left without length loses them."""
    if line.start_sample is None or line.end_sample is None:
        return line
    start = min(max(0, line.start_sample + shift), length)
    end = min(max(0, line.end_sample + shift), length)
    return line.model_copy(update={"start_sample": start, "end_sample": end}) if end > start else _untimed(line)


def after_redo(
    lines: Sequence[LyricLine], span: Range, *, marked: Iterable[str], new: Sequence[LyricLine], insert_after: str = "",
) -> list[LyricLine]:
    """The marked lines are replaced by the new ones. With none marked the new ones go after ``insert_after``, or first."""
    chosen = set(marked)
    kept: list[LyricLine] = []
    place = 0 if not chosen and not insert_after else None
    for line in lines:
        if line.id in chosen:
            if place is None:
                place = len(kept)
            continue
        touched = line.start_sample is not None and line.end_sample is not None \
            and _overlap(line.start_sample, line.end_sample, span) > 0
        kept.append(_untimed(line) if touched else line)
        if not chosen and line.id == insert_after:
            place = len(kept)
    if place is None:
        place = len(kept)
    section = _section_at(lines, chosen, insert_after)
    fresh = [line if line.section else line.model_copy(update={"section": section}) for line in new]
    return [*kept[:place], *fresh, *kept[place:]]


def _section_at(lines: Sequence[LyricLine], chosen: set[str], insert_after: str) -> str:
    for line in lines:
        if line.id in chosen or (not chosen and line.id == insert_after):
            return line.section
    return ""


def after_continue(
    lines: Sequence[LyricLine], join: int, *, dropped: Iterable[str], new: Sequence[LyricLine],
) -> list[LyricLine]:
    gone = set(dropped)
    return [*(_moved(line, 0, join) for line in lines if line.id not in gone), *new]


def after_intro(
    lines: Sequence[LyricLine], join: int, shift: int, length: int, *, new: Sequence[LyricLine],
) -> list[LyricLine]:
    """New lines first. A line that was sung before the join point is gone with it."""
    gone = set(lines_in(lines, (0, join))) if join else set()
    return [*new, *(_moved(line, shift, length) for line in lines if line.id not in gone)]


def after_trim(lines: Sequence[LyricLine], start: int, end: int) -> list[LyricLine]:
    """Timed lines that were cut away go; lines without times stay for the owner to check."""
    stay = set(lines_in(lines, (start, end)))
    return [_moved(line, -start, end - start) for line in lines if not line.timed or line.id in stay]


def with_engine_times(lines: Sequence[LyricLine], times: Iterable[LineTime], span: Range) -> list[LyricLine]:
    """Add the engine's times to lines that have none, as suggestions, where they lie inside the remade part."""
    found = {time.index: time for time in times}
    out: list[LyricLine] = []
    for index, line in enumerate(lines):
        time = found.get(index)
        if time is None or line.timed:
            out.append(line)
            continue
        start, end = max(time.start_sample, span[0]), min(time.end_sample, span[1])
        out.append(line if end <= start else line.model_copy(
            update={"start_sample": start, "end_sample": end, "time_source": "suggested"},
        ))
    return out


def suggested_regions(lines: Sequence[LyricLine], length: int, prefix: str) -> list[Region]:
    """Sections as regions, from lines with suggested times: each runs to the start of the next."""
    starts: list[tuple[str, int]] = []
    section = ""
    for line in lines:
        if line.start_sample is None or not line.section or line.section == section:
            continue
        section = line.section
        if not starts or line.start_sample > starts[-1][1]:
            starts.append((section, line.start_sample))
    if not starts:
        return []
    ends = [start for _label, start in starts[1:]] + [length]
    return [
        Region(id=f"{prefix}-r{number}", label=label, start_sample=start, end_sample=end, source="suggested")
        for number, ((label, start), end) in enumerate(zip(starts, ends, strict=True), start=1) if end > start
    ]


# Regions --------------------------------------------------------------------------------------------------------------


def regions_after_redo(regions: Iterable[Region], span: Range) -> list[Region]:
    """A redo moves nothing, so every region stays; one that touches the new part has to be confirmed again."""
    return [
        region.model_copy(update={"source": "suggested", "confidence": None})
        if _overlap(region.start_sample, region.end_sample, span) else region
        for region in regions
    ]


def regions_moved(regions: Iterable[Region], shift: int, length: int, *, first: int = 0) -> list[Region]:
    """Regions moved by ``shift`` and cut to ``first``..``length``; one with nothing left goes."""
    out: list[Region] = []
    for region in regions:
        start = min(max(first, region.start_sample + shift), length)
        end = min(max(first, region.end_sample + shift), length)
        if end > start:
            out.append(region.model_copy(update={"start_sample": start, "end_sample": end}))
    return out
