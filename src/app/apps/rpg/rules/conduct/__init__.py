"""The hero's conduct (docs/rpg/design/conduct-and-character.md, sections 3 to 5): what their own deeds say of them, on
four scales. ``counting`` says which of a turn's deeds count, and for what; the arithmetic is the part's own
(``foundation/state/conduct_book.py``). ``telling`` words it for the player's screen, and ``ways`` says which ways of a
quest it opens.

It belongs to the player and to conditions code checks: no prompt of any kind ever holds it.
"""
