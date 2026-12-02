import pytest

from eval.sus import calculate_sus


@pytest.mark.parametrize(
    "answers,expected",
    [
        ([5, 1] * 5, 100),
        ([1, 5] * 5, 0),
        ([3] * 10, 50),
        ([4, 2] * 5, 75),
        ([1] * 10, 50),
        ([5] * 10, 50),
    ],
)
def test_sus_score(answers, expected):
    assert calculate_sus(answers) == expected


@pytest.mark.parametrize(
    "answers",
    [
        [],
        [3] * 9,
        [3] * 11,
        [0] * 10,
        [6] * 10,
        [2.5] * 10,
        ["3"] * 10,
    ],
)
def test_invalid_answers(answers):
    with pytest.raises(ValueError):
        calculate_sus(answers)
