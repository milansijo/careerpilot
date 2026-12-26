from collections import Counter
from urllib.parse import urlsplit

import pytest

from app.courses import COURSES, find_course


def test_every_course_has_a_direct_secure_link():
    for course in COURSES.values():
        link = urlsplit(course.url)
        assert link.scheme == "https" and link.netloc, course.id
        assert not link.query, f"{course.id} links to a search"
        assert course.name and course.by and course.covers, course.id


def test_links_are_not_repeated():
    assert max(Counter(c.url for c in COURSES.values()).values()) == 1


def test_levels_and_sizes_are_known():
    assert {c.level for c in COURSES.values()} == {"beginner", "intermediate", "advanced"}
    assert {c.size for c in COURSES.values()} == {"short", "medium", "long"}


@pytest.mark.parametrize("text", ["kaggle-pandas", " Kaggle-Pandas ", "kaggle_pandas"])
def test_finds_a_course_despite_small_slips(text):
    assert find_course(text).url == "https://www.kaggle.com/learn/pandas"


@pytest.mark.parametrize("text", ["", "https://evil.example", "totally-unknown-course"])
def test_never_guesses_an_unknown_course(text):
    assert find_course(text) is None
