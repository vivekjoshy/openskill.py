"""
Tests for the :code:`present` argument, common to all Weng-Lin models.
"""

import copy
import math
from typing import Any

import pytest

from openskill.models import MODELS, BradleyTerryFull

PRESENT = [[1, 0.5], [0.3, 0.9, 0.7], [0.6]]
FULL = [[1, 1], [1, 1, 1], [1]]
RANKS = [2, 1, 3]


def _teams(model: Any) -> list[list[Any]]:
    """
    Teams of different sizes and ratings.
    """
    r = model.rating
    return [
        [r(mu=27, sigma=6), r(mu=21, sigma=8)],
        [r(mu=25, sigma=7), r(mu=29, sigma=3), r(mu=20, sigma=5)],
        [r(mu=24, sigma=4)],
    ]


def _values(teams: list[list[Any]]) -> list[tuple[float, float]]:
    """
    The mu and sigma of every player.
    """
    return [(player.mu, player.sigma) for team in teams for player in team]


def _assert_close(actual: list[list[Any]], expected: list[list[Any]]) -> None:
    """
    Compare the mu and sigma of every player.
    """
    assert len(_values(actual)) == len(_values(expected))
    for left, right in zip(_values(actual), _values(expected)):
        assert left == pytest.approx(right)


@pytest.mark.parametrize("model", MODELS)
def test_full_presence_changes_nothing(model) -> None:
    """
    Everyone being there for the full match is the default.
    """
    model = model()
    teams = _teams(model)
    assert _values(model.rate(teams, ranks=RANKS, present=FULL)) == _values(
        model.rate(teams, ranks=RANKS)
    )
    assert _values(model.rate(teams, present=FULL)) == _values(model.rate(teams))
    assert model.predict_win(teams, present=FULL) == model.predict_win(teams)
    assert model.predict_draw(teams, present=FULL) == model.predict_draw(teams)
    assert model.predict_rank(teams, present=FULL) == model.predict_rank(teams)


@pytest.mark.parametrize("model", MODELS)
def test_player_shares_of_the_update(model) -> None:
    """
    Hua & Weng (2026), eq. 14a: the change in mu is (α σ² / σ_team²) Ω, and
    eq. 16: the part of σ² that goes away is (α σ / σ_team)² Δ. Ω, Δ and σ_team
    are the same for all players on a team.
    """
    model = model(tau=0)
    teams = _teams(model)
    rated = model.rate(teams, ranks=RANKS, present=PRESENT)
    for before, after, team_present in zip(teams, rated, PRESENT):
        omegas = [
            (new.mu - old.mu) / (alpha * old.sigma**2)
            for old, new, alpha in zip(before, after, team_present)
        ]
        deltas = [
            (1 - (new.sigma / old.sigma) ** 2) / (alpha * old.sigma) ** 2
            for old, new, alpha in zip(before, after, team_present)
        ]
        assert omegas == pytest.approx([omegas[0]] * len(omegas))
        assert deltas == pytest.approx([deltas[0]] * len(deltas))


def test_agrees_with_the_paper() -> None:
    """
    The complete update of a two team match, from equations 13 to 16 of
    Hua & Weng (2026), with Ω and Δ of Weng & Lin (2011) for Bradley-Terry.
    """
    model = BradleyTerryFull(tau=0)
    teams = _teams(model)[:2]
    present = PRESENT[:2]

    mu_won, mu_lost = (
        sum(a * p.mu for p, a in zip(team, alphas))
        for team, alphas in zip(teams, present)
    )
    variances = [
        sum(a**2 * p.sigma**2 for p, a in zip(team, alphas))
        for team, alphas in zip(teams, present)
    ]
    c = math.sqrt(sum(variances) + 2 * model.beta**2)
    p_won = 1 / (1 + math.exp((mu_lost - mu_won) / c))

    rated = model.rate(teams, present=present)
    for team, new_team, alphas, variance, outcome in zip(
        teams, rated, present, variances, [1 - p_won, p_won - 1]
    ):
        omega = variance / c * outcome
        delta = math.sqrt(variance) / c * (variance / c**2) * p_won * (1 - p_won)
        for old, new, a in zip(team, new_team, alphas):
            share = a * old.sigma**2 / variance
            assert new.mu == pytest.approx(old.mu + share * omega)
            assert new.sigma == pytest.approx(
                old.sigma * math.sqrt(1 - a * share * delta)
            )


@pytest.mark.parametrize("model", MODELS)
def test_absent_player(model) -> None:
    """
    A player with 0 keeps the same rating, even with tau, and the others get
    the result of a match without that player.
    """
    model = model(tau=0.5)
    r = model.rating
    a, b, c, d = r(mu=30), r(mu=20, name="b"), r(mu=28), r(mu=22)

    [[a1, b1], [c1, d1]] = model.rate([[a, b], [c, d]], present=[[1, 0], [1, 1]])
    [[a2], [c2, d2]] = model.rate([[a], [c, d]])

    _assert_close([[a1, c1, d1]], [[a2, c2, d2]])
    assert (b1.mu, b1.sigma, b1.name, b1.id) == (b.mu, b.sigma, b.name, b.id)


@pytest.mark.parametrize("model", MODELS)
def test_present_stays_with_its_team(model) -> None:
    """
    Ranks and scores change the order of the teams inside the model.
    """
    model = model()
    teams = _teams(model)
    first, second, third = model.rate(teams, ranks=RANKS, present=PRESENT)
    b, a, c = model.rate(
        [teams[1], teams[0], teams[2]],
        present=[PRESENT[1], PRESENT[0], PRESENT[2]],
    )
    _assert_close([first, second, third], [a, b, c])
    _assert_close(model.rate(teams, scores=[10, 30, 5], present=PRESENT), [a, b, c])


@pytest.mark.parametrize("model", MODELS)
def test_works_with_other_options(model) -> None:
    """
    Weights, scores, margins, tau and limit_sigma can be used together with it.
    """
    model = model(margin=2.0)
    teams = _teams(model)
    options = {"scores": [10, 30, 5], "weights": [[1, 2], [3, 1, 2], [1]]}

    assert _values(model.rate(teams, present=FULL, **options)) == _values(
        model.rate(teams, **options)
    )

    rated = model.rate(teams, present=PRESENT, tau=3, limit_sigma=True, **options)
    for (mu, sigma), (_, old_sigma) in zip(_values(rated), _values(teams)):
        assert math.isfinite(mu)
        assert sigma <= old_sigma


@pytest.mark.parametrize("model", MODELS)
def test_does_not_change_arguments(model) -> None:
    """
    The teams and present that the user passes stay the same.
    """
    model = model()
    teams = _teams(model)
    present = copy.deepcopy(PRESENT)
    before = _values(teams)
    model.rate(teams, ranks=RANKS, present=present)
    model.predict_win(teams, present=present)
    model.predict_draw(teams, present=present)
    model.predict_rank(teams, present=present)
    assert _values(teams) == before
    assert present == PRESENT


@pytest.mark.parametrize("model", MODELS)
def test_predictions(model) -> None:
    """
    A team that misses a player for half of the match has a smaller chance.
    """
    model = model()
    r = model.rating
    teams = [[r(), r()], [r(), r()]]
    half = [[1, 0.5], [1, 1]]

    first, second = model.predict_win(teams, present=half)
    assert first < 0.5
    assert first + second == pytest.approx(1)
    assert [rank for rank, _ in model.predict_rank(teams, present=half)] == [2, 1]
    assert model.predict_draw(teams, present=half) < model.predict_draw(teams)


@pytest.mark.parametrize("model", MODELS)
def test_predictions_leave_out_absent_players(model) -> None:
    """
    A player with 0 doesn't count, also where the number of players matters.
    """
    model = model()
    r = model.rating
    teams = [[r(mu=30), r()], [r()], [r(mu=20)]]
    without = [[teams[0][0]], teams[1], teams[2]]
    absent = [[1, 0], [1], [1]]
    assert model.predict_win(teams, present=absent) == model.predict_win(without)
    assert model.predict_draw(teams, present=absent) == model.predict_draw(without)
    assert model.predict_rank(teams, present=absent) == model.predict_rank(without)


@pytest.mark.parametrize("model", MODELS)
def test_predictions_with_a_repeated_rating(model) -> None:
    """
    The same rating object in two places is scaled separately in each place.
    """
    model = model()
    player = model.rating()
    half = [[0.5, 0.5], [1]]
    assert model.predict_win(
        [[player, player], [player]], present=half
    ) == model.predict_win(
        [[model.rating(), model.rating()], [model.rating()]], present=half
    )


@pytest.mark.parametrize(
    "method", ["rate", "predict_win", "predict_draw", "predict_rank"]
)
@pytest.mark.parametrize("model", MODELS)
def test_errors(model, method) -> None:
    """
    Arguments that would silently give wrong ratings raise an error.
    """
    r = model().rating
    teams = [[r(), r()], [r()]]
    call = getattr(model(), method)

    # Not a fraction
    for value in [30, 1.01, -0.1, math.nan, math.inf]:
        with pytest.raises(ValueError, match="from 0 to 1"):
            call(teams, present=[[1, value], [1]])

    # Wrong types
    wrong_type: Any
    for wrong_type in ["present", ((1, 1), (1,))]:
        # MyPyC has its own message for these
        with pytest.raises(TypeError):
            call(teams, present=wrong_type)
    for wrong_type in [
        [(1, 1), [1]],
        [[1, "1"], [1]],
        [[1, True], [1]],
        [[1, None], [1]],
    ]:
        with pytest.raises(TypeError, match="list of lists"):
            call(teams, present=wrong_type)

    # Wrong shape
    for wrong_shape in [[], [[1, 1]], [[1], [1]], [[1, 1], [1, 1]]]:
        with pytest.raises(ValueError, match="same number of elements"):
            call(teams, present=wrong_shape)

    # Nobody on the team was there
    with pytest.raises(ValueError, match="at least one player"):
        call(teams, present=[[0, 0], [1]])

    # Balance has its own weights
    with pytest.raises(ValueError, match="balance"):
        getattr(model(balance=True), method)(teams, present=[[1, 1], [1]])
