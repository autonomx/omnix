"""Letting several days pass in one line (docs/rpg/design/after-hollowmere-plan.md, section 2): how long it may be and
until what (``asked``), where the hero stays meanwhile and what each night needs (``staying``), whether there is food and
drink for the day ahead (``provisions``), the rents and debts that fall due (``payments``), what is a reason to stop
(``stops``, looked for by ``look``) and which reasons have stopped them already (``marks``), the place as it is at another
hour of the day (``views``), and how it is told (``telling``).

Each only reads the campaign. The days themselves are lived by ``session/turn/days.py``, a stretch at a time through what
every turn passes through, so nothing happens in them that wouldn't have happened in the same days asked for one by one.
"""
