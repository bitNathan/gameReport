import itertools
import json
import re
import sqlite3

import pandas as pd
import pytest

from grpt import create_dashboard
from grpt.create_dashboard import (
    build_page, feed_order, heatmap, last_days, query, spread_missed_days
)
from grpt.feed import feed_fields
from grpt.parse_xml import new_game_record
from grpt.write_to_sqlite import write_to_sqlite

POPULAR = [f"games.xml?page={page}" for page in (1, 2, 3)]
PUZZLE = "games/genre-puzzle.xml"
PUZZLE_2, PUZZLE_3 = f"{PUZZLE}?page=2", f"{PUZZLE}?page=3"
RACING = "games/tag-racing.xml"


def _build_db(folder, runs):
    """runs: {run_id: {feed path: [game id, ...] in rank order}}"""
    seconds = itertools.count()
    lines = []
    for run_id, feeds in runs.items():
        for path, ids in feeds.items():
            timestamp = f"{run_id}.{next(seconds):06}"
            lines.append([{
                **new_game_record(),
                "timestamp_retrieved": timestamp,
                "id": id_,
                "name": f"game {id_}",
                "rank": rank,
                **feed_fields(f"https://itch.io/{path}", rank, run_id),
            } for rank, id_ in enumerate(ids, start=1)])
    source = folder / "data.jsonl"
    source.write_text("".join(json.dumps(line) + "\n" for line in lines))
    write_to_sqlite(source, folder / "data.db")
    return folder / "data.db"


def _rows(df):
    return list(df.itertuples(index=False, name=None))


@pytest.fixture
def db(tmp_path):
    popular = dict(zip(POPULAR, ([1, 2], [3], [4])))
    return _build_db(tmp_path, {
        "2026-12-20T04:50:00": {**popular, PUZZLE: [1, 4, 9], RACING: [8]},
        # superseded by the later run that day
        "2026-12-21T04:50:00": {**popular, PUZZLE: [70, 71, 72]},
        "2026-12-21T09:00:00": {**popular, PUZZLE: [9, 1, 5], RACING: [8]},
        # page 3 of the popular list is missing
        "2026-12-22T04:50:00": {
            POPULAR[0]: [1], POPULAR[1]: [2], PUZZLE: [5, 6, 9]},
    })


def test_query_is_read_only(db, tmp_path, monkeypatch):
    monkeypatch.setattr(create_dashboard, "SQL_DIR", tmp_path)
    (tmp_path / "write.sql").write_text("DELETE FROM game_records")

    with pytest.raises(pd.errors.DatabaseError, match="readonly"):
        query(db, "write")


def test_query_does_not_create_a_missing_db(tmp_path):
    with pytest.raises(sqlite3.OperationalError):
        query(tmp_path / "missing.db", "new_games_in_genre")
    assert not (tmp_path / "missing.db").exists()


def test_genre_representation_in_overall_top(db):
    # zeros are kept, and the day without popular page 3 is left out
    assert _rows(query(db, "genre_representation_in_overall_top")) == [
        ("2026-12-20", "games/genre-puzzle", 2),
        ("2026-12-20", "games/tag-racing", 0),
        ("2026-12-21", "games/genre-puzzle", 1),
        ("2026-12-21", "games/tag-racing", 0),
    ]


def test_new_games_in_genre(db):
    assert _rows(query(db, "new_games_in_genre")) == [
        ("2026-12-21", "games/genre-puzzle", 1, 1),
        ("2026-12-21", "games/tag-racing", 0, 1),
        ("2026-12-22", "games/genre-puzzle", 1, 1),
    ]


def test_new_games_in_overall_top(tmp_path):
    first = dict(zip(POPULAR, ([1, 2], [3], [4])))
    second = dict(zip(POPULAR, ([1, 5], [6], [7])))
    db = _build_db(tmp_path, {
        "2026-12-20T04:50:00": {**first, PUZZLE: [1, 6], RACING: [2]},
        # not compared with: page 3 of the popular list is missing
        "2026-12-21T04:50:00": {POPULAR[0]: [5, 6], PUZZLE: [5, 6]},
        # 5 and 6 are new to the popular list, though 6 was already in
        # puzzle; 1 isn't new; 8 is new to puzzle but not popular
        "2026-12-22T04:50:00": {**second, PUZZLE: [1, 5, 6, 8], RACING: [1]},
    })

    assert _rows(query(db, "new_games_in_overall_top")) == [
        ("2026-12-22", "games/genre-puzzle", 2, 2),
        ("2026-12-22", "games/tag-racing", 0, 2),
    ]


def test_deeper_genre_pages_count_towards_overall_top(tmp_path):
    first = dict(zip(POPULAR, ([1, 2], [3], [4])))
    second = dict(zip(POPULAR, ([1, 5], [6], [7])))
    db = _build_db(tmp_path, {
        "2026-12-20T04:50:00": {**first, PUZZLE: [1, 9]},
        # 6 moved down a page between two requests, so it's listed twice
        "2026-12-21T04:50:00": {
            **second, PUZZLE: [1, 6], PUZZLE_2: [6, 5], PUZZLE_3: [7, 9]},
    })

    assert _rows(query(db, "genre_representation_in_overall_top")) == [
        ("2026-12-20", "games/genre-puzzle", 1),
        ("2026-12-21", "games/genre-puzzle", 4),
    ]
    assert _rows(query(db, "new_games_in_overall_top")) == [
        ("2026-12-21", "games/genre-puzzle", 3, 1),
    ]


def test_genre_with_a_gap_in_its_pages_is_left_out(tmp_path):
    popular = dict(zip(POPULAR, ([1, 2], [3], [4])))
    db = _build_db(tmp_path, {
        "2026-12-20T04:50:00": {**popular, PUZZLE: [1], RACING: [2]},
        # puzzle page 1 failed, so its count would be too low
        "2026-12-21T04:50:00": {
            **popular, PUZZLE_2: [2], PUZZLE_3: [3], RACING: [2]},
    })

    for name in ("genre_representation_in_overall_top",
                 "new_games_in_overall_top"):
        df = query(db, name)
        assert list(df[df["day"] == "2026-12-21"]["feed"]) == [
            "games/tag-racing"]


def test_new_games_in_genre_only_compares_first_pages(tmp_path):
    db = _build_db(tmp_path, {
        "2026-12-20T04:50:00": {PUZZLE: [1, 2]},
        # 3 is new to page 1; 4 to 7 are only on pages not collected before
        "2026-12-21T04:50:00": {
            PUZZLE: [1, 3], PUZZLE_2: [4, 5], PUZZLE_3: [6, 7]},
        # 4 moved up to page 1
        "2026-12-22T04:50:00": {
            PUZZLE: [1, 4], PUZZLE_2: [3, 5], PUZZLE_3: [6, 7]},
    })

    assert _rows(query(db, "new_games_in_genre")) == [
        ("2026-12-21", "games/genre-puzzle", 1, 1),
        ("2026-12-22", "games/genre-puzzle", 1, 1),
    ]


def test_missed_days_are_counted(tmp_path):
    db = _build_db(tmp_path, {
        "2026-12-30T04:50:00": {PUZZLE: [1, 2], RACING: [8]},
        "2027-01-01T04:50:00": {PUZZLE: [1, 2]},
        "2027-01-02T04:50:00": {PUZZLE: [1, 3], RACING: [9]},
    })

    # racing missed one more day than puzzle did
    assert _rows(query(db, "new_games_in_genre")) == [
        ("2027-01-01", "games/genre-puzzle", 0, 2),
        ("2027-01-02", "games/genre-puzzle", 1, 1),
        ("2027-01-02", "games/tag-racing", 1, 3),
    ]


def test_spread_missed_days():
    df = pd.DataFrame(
        [("2026-12-31", "a", 4, 1),
         ("2027-01-02", "a", 13, 2),
         ("2027-01-02", "b", 9, 3)],
        columns=["day", "feed", "new_games", "days_covered"])

    spread = spread_missed_days(df, "new_games")

    assert sorted(_rows(spread[["feed", "day", "new_games"]])) == [
        ("a", "2026-12-31", 4),
        ("a", "2027-01-01", 6.5),
        ("a", "2027-01-02", 6.5),
        ("b", "2026-12-31", 3),
        ("b", "2027-01-01", 3),
        ("b", "2027-01-02", 3),
    ]


def test_last_days_counts_calendar_days():
    df = pd.DataFrame(
        {"day": ["2026-12-30", "2026-12-31", "2027-01-02", "2027-01-02"]})

    # 2027-01-01 was missed but still uses up a day
    assert list(last_days(df, 3)["day"]) == [
        "2026-12-31", "2027-01-02", "2027-01-02"]
    assert len(last_days(df, 30)) == 4


def test_feed_order_is_by_latest_value():
    df = pd.DataFrame(
        [("2026-12-20", "puzzle", 9), ("2026-12-21", "puzzle", 1),
         ("2026-12-20", "racing", 0), ("2026-12-21", "racing", 5),
         # not collected on the latest day
         ("2026-12-20", "rpg", 20)],
        columns=["day", "feed", "games"])

    assert list(feed_order(df, "games")) == ["racing", "puzzle", "rpg"]


def test_heatmap_keeps_the_given_order():
    df = pd.DataFrame(
        [("2026-12-20", "games/genre-visual-novel", 9),
         ("2026-12-21", "games/genre-visual-novel", 1),
         ("2026-12-20", "games/tag-racing", 0),
         ("2026-12-21", "games/tag-racing", 5),
         ("2026-12-21", "games/genre-rpg", 3)],
        columns=["day", "feed", "games"])
    order = pd.Index([
        "games/genre-visual-novel", "games/genre-puzzle", "games/tag-racing"])

    trace = heatmap(df, "games", order).data[0]

    # puzzle has no data but keeps its row; rpg isn't in the order, so last
    assert list(trace.y) == ["visual novel", "puzzle", "racing", "rpg"]
    assert list(trace.x) == ["2026-12-20", "2026-12-21"]
    assert trace.z[0].tolist() == [9, 1]
    assert trace.z[2].tolist() == [0, 5]


def test_heatmap_does_not_show_dates():
    df = pd.DataFrame([("2026-12-20", "games/genre-rpg", 9)],
                      columns=["day", "feed", "games"])

    fig = heatmap(df, "games", feed_order(df, "games"))

    assert fig.layout.xaxis.showticklabels is False
    assert "%{x}" not in fig.data[0].hovertemplate


def test_heatmap_is_only_cells_and_genres():
    df = pd.DataFrame([("2026-12-20", "games/genre-rpg", 9)],
                      columns=["day", "feed", "games"])

    layout = heatmap(df, "games", feed_order(df, "games")).layout

    assert layout.coloraxis.showscale is False
    # dragging would zoom instead of scrolling on a phone
    assert layout.xaxis.fixedrange and layout.yaxis.fixedrange


def test_heatmap_background_is_the_page_theme():
    df = pd.DataFrame([("2026-12-20", "games/genre-rpg", 9)],
                      columns=["day", "feed", "games"])

    layout = heatmap(df, "games", feed_order(df, "games")).layout

    # a solid color would stay light in dark mode
    assert layout.paper_bgcolor == layout.plot_bgcolor == "rgba(0,0,0,0)"
    # white lines would show between the cells in dark mode
    assert layout.xaxis.showgrid is False
    assert layout.yaxis.showgrid is False


def test_build_page_shows_only_the_last_days(db, monkeypatch):
    monkeypatch.setattr(create_dashboard, "DAYS_SHOWN", 1)
    columns = []

    def fake_heatmap(df, value, order):
        columns.append(sorted(df["day"].unique()))
        return heatmap(df, value, order)

    monkeypatch.setattr(create_dashboard, "heatmap", fake_heatmap)

    page = build_page(db)

    # the range covers every chart, and only the days shown
    assert "Data from 21 Dec 2026 – 22 Dec 2026" in page
    # 2026-12-22 has no complete popular list, so two charts end earlier
    assert columns == [["2026-12-21"], ["2026-12-21"], ["2026-12-22"]]


def test_build_page(db):
    page = build_page(db)

    assert page.startswith("<!DOCTYPE html>")
    # each figure is in its own section, as HTML
    sections = re.findall(r'<section id="(.*?)">(.*?)</section>', page, re.S)
    assert [name for name, _ in sections] == [
        "genre-representation-in-overall-top",
        "new-games-in-overall-top",
        "new-games-in-genre",
    ]
    assert all(html.count("Plotly.newPlot(") == 1 for _, html in sections)
    # no toolbar, and so no button to upload the data to Plotly
    assert page.count('"displayModeBar": false') == 3
    assert page.count('"showSendToCloud": false') == 3
