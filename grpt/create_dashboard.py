"""Builds a static HTML dashboard from data.db

    python -m grpt.create_dashboard
"""
import os
import sqlite3
import tomllib
from contextlib import closing
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from dotenv import load_dotenv
from jinja2 import Environment, FileSystemLoader, StrictUndefined
from plotly.offline import get_plotlyjs

SQL_DIR = Path(__file__).parent / "sql"
TEMPLATES = Environment(
    loader=FileSystemLoader(Path(__file__).parent / "templates"),
    autoescape=True,
    undefined=StrictUndefined,  # a misspelled field is an error, not a blank
)
DAYS_SHOWN = 14  # more columns than this are too narrow to read on a phone
# the toolbar also has a button that uploads the chart's data to Plotly
CONFIG = {"responsive": True, "displayModeBar": False,
          "showSendToCloud": False}

INK = "#191919"
SEQUENTIAL = ["#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"]


def query(db_path, name, params=None, **kwargs) -> pd.DataFrame:
    """Runs sql/<name>.sql read-only"""
    sql = (SQL_DIR / f"{name}.sql").read_text(encoding="utf-8")
    # mode=ro: read-only, and errors if the file is missing
    uri = Path(db_path).resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as con:
        return pd.read_sql_query(sql, con, params=params, **kwargs)


def _label(feed: str) -> str:
    """"games/genre-visual-novel" to "visual novel" """
    name = feed.removeprefix("games/")
    return name.removeprefix("genre-").removeprefix("tag-").replace("-", " ")


def last_days(df: pd.DataFrame, days: int) -> pd.DataFrame:
    """Rows from the last calendar days, counted back from the latest one"""
    first = pd.Timestamp(df["day"].max()) - pd.Timedelta(days=days - 1)
    return df[df["day"] >= first.strftime("%Y-%m-%d")]


def feed_order(df: pd.DataFrame, value: str) -> pd.Index:
    """Feeds by their value on the latest day, highest first"""
    grid = df.pivot(index="feed", columns="day", values=value)
    return grid.sort_values(
        grid.columns[-1], ascending=False, kind="stable").index


def heatmap(df: pd.DataFrame, value: str, order: pd.Index) -> go.Figure:
    """One row per feed, in the given order, and one column per day

    Dates are not shown. Height comes from the page template.
    """
    grid = df.pivot(index="feed", columns="day", values=value)
    # feeds missing from order go last rather than being dropped
    grid = grid.reindex(order.union(grid.index, sort=False))
    grid.index = grid.index.map(_label)
    fig = px.imshow(
        grid,
        text_auto=".1~f",
        aspect="auto",
        color_continuous_scale=SEQUENTIAL,
    )
    fig.update_traces(
        xgap=2, ygap=2, hovertemplate="%{y}: %{z:.1~f}<extra></extra>")
    fig.update_xaxes(
        type="category", title=None, showticklabels=False, ticks="",
        fixedrange=True)
    # fixedrange: no zoom, so dragging on a phone scrolls the page
    # automargin: only as much room as the genre names need
    fig.update_yaxes(title=None, fixedrange=True, automargin=True)
    return fig.update_layout(
        coloraxis_showscale=False,  # every cell shows its number
        margin={"l": 0, "r": 0, "t": 0, "b": 0},
        font={"family": "system-ui, sans-serif", "color": INK},
        plot_bgcolor="white",
        paper_bgcolor="white",
    )


def spread_missed_days(df: pd.DataFrame, value: str) -> pd.DataFrame:
    """Splits each value evenly over the days_covered up to its day"""
    spread = df.loc[df.index.repeat(df["days_covered"])]
    days_back = pd.to_timedelta(spread.groupby(level=0).cumcount(), unit="D")
    return spread.assign(**{
        "day": (pd.to_datetime(spread["day"]) - days_back)
        .dt.strftime("%Y-%m-%d"),
        value: spread[value] / spread["days_covered"],
    })


def _figure_html(fig: go.Figure) -> str:
    # plotly.js is in the template's head
    return fig.to_html(full_html=False, include_plotlyjs=False, config=CONFIG)


def _format_day(day: str) -> str:
    """"2026-12-05" to "5 Dec 2026" """
    date = pd.Timestamp(day)
    return f"{date.day} {date:%b %Y}"


def build_page(db_path) -> str:
    representation = query(db_path, "genre_representation_in_overall_top")
    new_in_overall_top = spread_missed_days(
        query(db_path, "new_games_in_overall_top"), "new_games")
    new_in_genre = spread_missed_days(
        query(db_path, "new_games_in_genre"), "new_games")
    # shared, so a genre is on the same row in every heatmap
    order = feed_order(representation, "games")

    representation, new_in_overall_top, new_in_genre = shown = [
        last_days(df, DAYS_SHOWN)
        for df in (representation, new_in_overall_top, new_in_genre)
    ]
    days = pd.concat([df["day"] for df in shown])

    return TEMPLATES.get_template("dashboard.html").render(
        plotlyjs=get_plotlyjs(),
        first_day=_format_day(days.min()),
        last_day=_format_day(days.max()),
        days_shown=DAYS_SHOWN,
        genre_representation_in_overall_top=_figure_html(
            heatmap(representation, "games", order)),
        new_games_in_overall_top=_figure_html(
            heatmap(new_in_overall_top, "new_games", order)),
        new_games_in_genre=_figure_html(
            heatmap(new_in_genre, "new_games", order)),
    )


def main():
    load_dotenv()
    config_path = os.getenv("GAME_REPORT_CONFIG") or "config.toml"
    with open(config_path, "rb") as fp:
        output_dir = Path(tomllib.load(fp)["OUTPUT_DIR"])
    page = build_page(output_dir / "data.db")
    out_path = output_dir / "dashboard.html"
    out_path.write_text(page, encoding="utf-8")
    print(f"Wrote {out_path}")


if __name__ == "__main__":
    main()
