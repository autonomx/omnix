"""Belief and culture (docs/rpg/design/belief-and-culture.md): a resolver over a world's creeds and cultures.

``rules/belief/`` reads creed and culture data and answers questions (who believes, whether a change broke a taboo,
what day it is, what standing the hero has); the systems that own each effect keep it (the plan's section 2). It owns
only the hero's creed, rites, pilgrimage, penance, forgiveness and sanctuary, and the day's record of taboos broken.
"""
