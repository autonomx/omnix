"""What each mechanic does with a planned act: one resolver a mechanic, by subject.

Every resolver takes the same ``Play`` and returns a ``Resolution``; ``session/turn/resolution.RESOLVERS`` names the one
that answers each mechanic. A resolver asks its rule, and turns the rule's answer into the turn: it decides nothing itself.
"""
