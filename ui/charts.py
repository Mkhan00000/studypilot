"""Dashboard charts. One hue is used throughout, because no chart compares series."""

from __future__ import annotations

import time

import plotly.graph_objects as go
import streamlit as st

from studypilot.progress import TopicProgress

from .components import esc

INK, MUTED, GRID, PETROL = "#14282B", "#536A6C", "#E3EAE9", "#0B5C5E"
# Light to dark, because the levels are steps of the same thing.
LEVEL_COLOURS = {"new": "#C9DAD8", "learning": "#5E9C9B", "mastered": "#0B5C5E"}
FONT = "Atkinson Hyperlegible Next, Segoe UI, sans-serif"


def exam_scores(scores: list[dict]) -> None:
    """Score per exam, in order. Only the latest point is labelled; hover shows the rest."""
    numbers = list(range(1, len(scores) + 1))
    details = [
        f"{time.strftime('%d %b %Y, %H:%M', time.localtime(s['at']))}<br>"
        f"{s['difficulty'].capitalize()}, {s['questions']} questions"
        for s in scores
    ]
    figure = go.Figure(
        go.Scatter(
            x=numbers,
            y=[s["percent"] for s in scores],
            mode="lines+markers+text",
            line={"color": PETROL, "width": 2},
            marker={"size": 9, "color": PETROL, "line": {"width": 2, "color": "#FFFFFF"}},
            text=[""] * (len(scores) - 1) + [f"{scores[-1]['percent']}%"],
            textposition="top center",
            textfont={"color": INK, "size": 15},
            customdata=details,
            hovertemplate="<b>%{y}%</b><br>%{customdata}<extra></extra>",
            cliponaxis=False,
        )
    )
    figure.update_layout(
        height=260,
        margin={"l": 48, "r": 24, "t": 24, "b": 48},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"family": FONT, "color": MUTED, "size": 13},
        hoverlabel={"bgcolor": INK, "font": {"color": "#FFFFFF", "family": FONT}},
        showlegend=False,
    )
    figure.update_xaxes(
        title="Exam", tickmode="array", tickvals=numbers if len(numbers) <= 12 else None,
        range=[0.6, max(len(numbers), 2) + 0.4], showgrid=False, zeroline=False,
        linecolor=GRID, fixedrange=True,
    )
    figure.update_yaxes(
        range=[0, 105], tickvals=[0, 50, 100], ticksuffix="%", gridcolor=GRID, zeroline=False,
        fixedrange=True,
    )
    st.plotly_chart(figure, width="stretch", theme=None, config={"displayModeBar": False},
                    alt="Line chart of mock exam scores in the order they were taken")


def card_levels(cards: dict[str, int]) -> None:
    """One bar split into new, learning and mastered."""
    parts = "".join(
        f'<div style="flex:{count};background:{LEVEL_COLOURS[level]}" title="{count} {level}"></div>'
        for level, count in cards.items() if count
    )
    legend = "".join(
        f'<span><i style="background:{LEVEL_COLOURS[level]}"></i>{count} {level}</span>'
        for level, count in cards.items()
    )
    st.html(f'<div class="sp-levels">{parts}</div><div class="sp-legend">{legend}</div>')


def topic_table(topics: list[TopicProgress], show_names: bool) -> None:
    """Every topic with a meter, a number and a note, so nothing depends on colour alone."""
    rows = []
    for topic in topics:
        if topic.mastery is not None:
            value, width = f"{topic.mastery:.0%}", topic.mastery * 100
        else:
            value, width = ("Not tested" if topic.is_covered else "Not started"), 0
        name = f"<br><small>{esc(topic.doc_name)}</small>" if show_names else ""
        rows.append(
            f'<div class="sp-topic"><div>{esc(topic.topic)}{name}</div>'
            f'<div class="sp-meter"><div style="width:{width:.0f}%"></div></div>'
            f'<div class="value">{value}</div></div>'
        )
    st.html("".join(rows))
