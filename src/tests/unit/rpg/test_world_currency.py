"""The world's money reader (world-economy.md, section 3)."""
from __future__ import annotations

import pytest

from app.apps.rpg.rules.economy import currency

CREDITS = {"currency": {"units": [{"id": "credit", "name": "credit", "plural": "credits", "worth": 1}]}}
CROWNS = {"currency": {"units": [{"id": "penny", "name": "penny", "plural": "pennies", "worth": 1},
                                 {"id": "crown", "name": "crown", "plural": "crowns", "worth": 60},
                                 {"id": "shilling", "name": "shilling", "plural": "shillings", "worth": 12}]}}


def test_a_world_that_names_no_money_counts_in_gold_silver_and_copper() -> None:
    assert currency.units({}) == currency.MEDIEVAL
    assert currency.say({}, 150) == "1 gold, 5 silver"
    assert currency.say(None, 8) == "8 copper"
    assert currency.say({}, 0) == "nothing"


def test_a_world_says_totals_in_its_own_coins_largest_first() -> None:
    assert currency.say(CREDITS, 150) == "150 credits"
    assert currency.say(CREDITS, 1) == "1 credit"
    assert [unit.id for unit in currency.units(CROWNS)] == ["crown", "shilling", "penny"]
    assert currency.say(CROWNS, 60 + 24 + 1) == "1 crown, 2 shillings, 1 penny"


def test_a_world_reads_amounts_in_its_own_words() -> None:
    assert currency.read(CREDITS, "That's fifty credits, or 12 credits for the small one.") == [50, 12]
    assert currency.read(CROWNS, "2 shillings and 3 pennies") == [27]
    assert currency.read({}, "1 gold, 2 silver") == [120]
    assert currency.read({}, "two silver rings and a silver chain") == []  # the metal, not the coin
    assert currency.read(CREDITS, "1 gold") == []  # gold is no coin here



def test_amounts_read_in_grouped_digits_and_compound_number_words() -> None:
    assert currency.read({}, "1,000 copper") == [1000]
    assert currency.read({}, "twenty-five copper") == [25]
    assert currency.read({}, "two hundred and fifty copper") == [250]
    assert currency.read({}, "a thousand copper and a hundred copper") == [1100]
    assert currency.read(CREDITS, "twelve hundred credits") == [1200]
    # neighbouring words never add up
    assert currency.read({}, "the guard wants a five gold fee") == [500]
    assert currency.read({}, "a ten silver purse") == [100]
    assert currency.read({}, "apples, ten a silver") == [10]
    assert currency.read({}, "give each one a copper") == [1]
    assert currency.read({}, "between five and ten gold") == [1000]
    assert currency.read({}, "a hundred and one copper") == [101]
    assert currency.read({}, "twenty five hundred gold") == [250000]
    assert currency.read({}, "hundred gold") == [10000]

@pytest.mark.parametrize("units", [
    [],
    [{"id": "a", "name": "a", "worth": 2}],  # the smallest is not worth 1
    [{"id": "a", "name": "bit", "worth": 1}, {"id": "b", "name": "bit", "worth": 10}],  # one word, two coins
    [{"id": "a", "name": "bit", "worth": 1}, {"id": "b", "name": "byte", "worth": 1}],  # two coins, one worth
    [{"id": f"u{index}", "name": f"coin{chr(97 + index)}", "worth": 10 ** index} for index in range(4)],  # four coins
    [{"id": "a", "name": "bit", "worth": True}],
])
def test_an_invalid_set_of_coins_falls_back_to_the_usual_money(units) -> None:
    assert currency.parse_units({"units": units}) is None
    assert currency.units({"currency": {"units": units}}) == currency.MEDIEVAL


def test_the_coin_words_name_the_worlds_coins_for_prompts_and_claims() -> None:
    assert currency.words(CREDITS) == ("credit", "credits")
    assert currency.words({}) == ("gold", "silver", "copper")
    assert "credits (worth 1)" in currency.told(CREDITS)


def test_the_game_master_is_told_the_worlds_own_money() -> None:
    from app.apps.rpg.narration.game_master.direction_call import _palette

    assert "money" not in _palette({"world_model": {}})
    world = {"currency": {"units": [{"id": "credit", "name": "credit", "plural": "credits", "worth": 1}]}}
    told = _palette({"world_model": world})["money"]
    assert "credits (worth 1)" in told and "counts units worth 1" in told and "copper" not in told
