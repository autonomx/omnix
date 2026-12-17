"""Family: kin, marriage, a home and children (docs/rpg/design/family.md).

All pure: each module reads the campaign and returns changes. The low reading (the tie graph, partner states, ages,
bands and shields) is ``foundation/state/kinship.py``, since the reducer holds the partner invariant and the
child-safety refusal; ``kin`` reads current kin, their history and lineage on top of it; ``outcomes`` is family's
consequence step; ``safety`` the refusals that keep harm from children.
"""
