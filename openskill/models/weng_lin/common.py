"""
Common functions for the Weng-Lin models.
"""

import copy
import sys
from itertools import zip_longest
from statistics import NormalDist
from typing import Any

from openskill.models.common import _matrix_transpose

_normal = NormalDist()


def _unwind(tenet: list[float], objects: list[Any]) -> tuple[list[Any], list[float]]:
    """
    Retain the stochastic tenet of a sort to revert original sort order.

    :param tenet: A list of tenets for each object in the list.

    :param objects: A list of teams to sort.
    :return: Ordered objects and their tenets.
    """

    def _pick_zeroth_index(item: tuple[float, Any]) -> float:
        """
        Returns the first item in a list.

        :param item: A list of objects.
        :return: The first item in the list.
        """
        return item[0]

    def _sorter(
        objects_to_sort: list[Any],
    ) -> tuple[list[Any], list[float]]:
        """
        Sorts a list of objects based on a tenet.

        :param objects_to_sort: A list of objects to sort.
        :return: A tuple of the sorted objects and their tenets.
        """
        matrix = [[tenet[i], [x, i]] for i, x in enumerate(objects_to_sort)]
        unsorted_matrix = _matrix_transpose(matrix)
        if unsorted_matrix:
            zipped_matrix = list(zip(unsorted_matrix[0], unsorted_matrix[1]))
            zipped_matrix = sorted(zipped_matrix, key=_pick_zeroth_index)
            sorted_matrix = [x for _, x in zipped_matrix]
            return [x for x, _ in sorted_matrix], [x for _, x in sorted_matrix]
        else:
            return [], []

    return _sorter(objects) if isinstance(objects, list) else _sorter


def phi_major(x: float) -> float:
    """
    Normal cumulative distribution function.

    :param x: A number.
    :return: A number.
    """
    return _normal.cdf(x)


def phi_major_inverse(x: float) -> float:
    """
    Normal inverse cumulative distribution function.

    :param x: A number.
    :return: A number.
    """
    return _normal.inv_cdf(x)


def phi_minor(x: float) -> float:
    """
    Normal probability density function.

    :param x: A number.
    :return: A number.
    """
    return _normal.pdf(x)


def v(x: float, t: float) -> float:
    """
    The function :math:`V` as defined in :cite:t:`JMLR:v12:weng11a`

    :param x: A number.
    :param t: A number.
    :return: A number.
    """
    xt = x - t
    denominator = phi_major(xt)
    return (
        -xt if (denominator < sys.float_info.epsilon) else phi_minor(xt) / denominator
    )


def w(x: float, t: float) -> float:
    """
    The function :math:`W` as defined in :cite:t:`JMLR:v12:weng11a`

    :param x: A number.
    :param t: A number.
    :return: A number.
    """
    xt = x - t
    denominator = phi_major(xt)
    if denominator < sys.float_info.epsilon:
        return 1 if (x < 0) else 0
    return v(x, t) * (v(x, t) + xt)


def vt(x: float, t: float) -> float:
    r"""
    The function :math:`\tilde{V}` as defined in :cite:t:`JMLR:v12:weng11a`

    :param x: A number.
    :param t: A number.
    :return: A number.
    """
    xx = abs(x)
    b = phi_major(t - xx) - phi_major(-t - xx)
    if b < 1e-5:
        if x < 0:
            return -x - t
        return -x + t
    a = phi_minor(-t - xx) - phi_minor(t - xx)
    return (-a if x < 0 else a) / b


def wt(x: float, t: float) -> float:
    r"""
    The function :math:`\tilde{W}` as defined in :cite:t:`JMLR:v12:weng11a`

    :param x: A number.
    :param t: A number.
    :return: A number.
    """
    xx = abs(x)
    b = phi_major(t - xx) - phi_major(-t - xx)
    if b < sys.float_info.epsilon:
        return 1.0
    return ((t - xx) * phi_minor(t - xx) + (t + xx) * phi_minor(-t - xx)) / b + vt(
        x, t
    ) * vt(x, t)


def _ladder_pairs(teams: list[Any]) -> list[list[Any]]:
    """
    Returns a list of pairs of ranks that are adjacent in the ladder.

    :param teams: A list of teams.
    :return: A list of pairs of teams that are adjacent in the ladder.
    """
    left: list[Any] = [None]
    left.extend(teams[:-1])
    right: list[Any] = list(teams[1:])
    right.append(None)
    zipped_lr = zip_longest(left, right)
    result = []
    for _left, _right in zipped_lr:
        if _left and _right:
            result.append([_left, _right])
        elif _left and not _right:
            result.append([_left])
        elif not _left and _right:
            result.append([_right])
        else:
            result.append([])
    return result


def _check_present(teams: list[list[Any]], present: Any, balance: bool) -> None:
    """
    Ensure the present argument is valid. A wrong value gives wrong ratings
    without any sign of it, for instance when minutes are passed instead of a
    fraction, so every problem raises an error.

    :param teams: A list of teams that are already validated.
    :param present: The value of the present argument.
    :param balance: Whether the model has balance turned on.
    """
    if present is None:
        return

    if balance:
        raise ValueError("Argument 'present' cannot be used with a 'balance' model.")

    if not isinstance(present, list):
        raise TypeError(
            f"Argument 'present' must be a list of lists of 'float' values, "
            f"not '{present.__class__.__name__}'."
        )

    if len(present) != len(teams):
        raise ValueError(
            f"Argument 'present' must have the same number of elements as"
            f" 'teams', not {len(present)}."
        )

    for team, team_present in zip(teams, present):
        if not isinstance(team_present, list):
            raise TypeError(
                f"Argument 'present' must be a list of lists of 'float' values, "
                f"not '{team_present.__class__.__name__}'."
            )

        if len(team_present) != len(team):
            raise ValueError(
                f"Argument 'present' must have the same number of elements "
                f"as each team in 'teams', not {len(team_present)}."
            )

        for fraction in team_present:
            if isinstance(fraction, bool) or not isinstance(fraction, (int, float)):
                raise TypeError(
                    f"Argument 'present' must be a list of lists of 'float' values, "
                    f"not '{fraction.__class__.__name__}'."
                )

            if not 0 <= fraction <= 1:
                raise ValueError(
                    f"Argument 'present' must only have values from 0 to 1, "
                    f"not {fraction}."
                )

        if not any(team_present):
            raise ValueError(
                "Argument 'present' must be more than 0 for at least one player "
                "on each team."
            )


def _enter_match(teams: list[list[Any]], present: list[list[float]]) -> None:
    r"""
    Scale the players, in place, by the fraction of the match they were present.

    The strength of a team in :cite:t:`hua2026general` is the weighted sum
    :math:`\sum_j \alpha_j \theta_j`, which has the mean
    :math:`\sum_j \alpha_j \mu_j` and the variance
    :math:`\sum_j \alpha_j^2 \sigma_j^2`. The models add up the :math:`\mu` and
    :math:`\sigma^2` of the players they are given, so scaling the players
    gives those sums without changing the models.

    :param teams: A list of teams, which must be copies of what the user passed.
    :param present: The fraction of the match each player was present for.
    """
    for team, team_present in zip(teams, present):
        for player, fraction in zip(team, team_present):
            player.mu *= fraction
            player.sigma *= fraction


def _leave_match(
    original_teams: list[list[Any]],
    teams: list[list[Any]],
    present: list[list[float]],
) -> None:
    r"""
    Undo :func:`_enter_match`, in place, on the teams a model has updated.

    A player then has the update in equations 14a and 16 of
    :cite:t:`hua2026general`. A player who was not present keeps the original
    rating.

    :param original_teams: The teams that the user passed.
    :param teams: The updated teams, in the same order.
    :param present: The fraction of the match each player was present for.
    """
    for original_team, team, team_present in zip(original_teams, teams, present):
        for original, player, fraction in zip(original_team, team, team_present):
            if fraction == 0:
                player.mu = original.mu
                player.sigma = original.sigma
            else:
                player.mu /= fraction
                player.sigma /= fraction


def _present_teams(
    teams: list[list[Any]], present: list[list[float]] | None, balance: bool
) -> list[list[Any]]:
    """
    Get the teams a prediction should use. The players are scaled, and players
    who are not present are left out, so they don't add to the player count.

    :param teams: A list of teams that are already validated.
    :param present: The fraction of the match each player is present for.
    :param balance: Whether the model has balance turned on.
    :return: The same teams if present is not given, otherwise scaled copies.
    """
    _check_present(teams, present, balance)
    if present is None:
        return teams

    # Copy each player on its own, so a rating that is in a match twice is only
    # scaled once.
    scaled_teams = [[copy.deepcopy(player) for player in team] for team in teams]
    _enter_match(scaled_teams, present)
    return [
        [player for player, fraction in zip(team, team_present) if fraction > 0]
        for team, team_present in zip(scaled_teams, present)
    ]
