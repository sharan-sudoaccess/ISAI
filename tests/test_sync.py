"""Tests for the SyncEngine (binary-search synchronization)."""

import random

from lyrics.sync import SyncEngine


def test_find_index_before_first() -> None:
    engine = SyncEngine([1000, 5000, 9000])
    assert engine.find_index(0) == -1
    assert engine.find_index(999) == -1


def test_find_index_exact_and_between() -> None:
    engine = SyncEngine([1000, 5000, 9000])
    assert engine.find_index(1000) == 0
    assert engine.find_index(4999) == 0
    assert engine.find_index(5000) == 1
    assert engine.find_index(8999) == 1
    assert engine.find_index(9000) == 2
    assert engine.find_index(100000) == 2


def test_unsorted_input_is_sorted() -> None:
    engine = SyncEngine([9000, 1000, 5000])
    assert engine.find_index(7000) == 1


def test_offset_rebase() -> None:
    engine = SyncEngine([1000, 5000])
    engine.rebase(500)
    assert engine.find_index(1500) == 0


def test_random_consistency_with_linear_scan() -> None:
    times = sorted(random.sample(range(0, 1_000_000), 500))
    engine = SyncEngine(times)
    for _ in range(200):
        pos = random.randint(0, 1_000_000)
        expected = max((i for i, t in enumerate(times) if t <= pos), default=-1)
        assert engine.find_index(pos) == expected


def test_line_time_and_total() -> None:
    engine = SyncEngine([1000, 2000])
    assert engine.line_time(0) == 1000
    assert engine.line_time(5) == -1
    assert engine.total_lines() == 2
