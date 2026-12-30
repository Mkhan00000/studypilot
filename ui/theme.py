"""The small amount of CSS that .streamlit/config.toml cannot express."""

import streamlit as st

CSS = """
<style>
:root {
  --ink: #14282B; --muted: #536A6C; --petrol: #0B5C5E; --petrol-soft: #E4F0F0;
  --paper: #EFF4F3; --line: #D3DDDB; --mark: #FFE680; --good: #2B7350; --bad: #B3402A;
  --heading: 'Bricolage Grotesque', 'Segoe UI', sans-serif;
}
.stMainBlockContainer { max-width: 1040px; padding-top: 3rem; padding-bottom: 5rem; }
h1, h2, h3 { letter-spacing: -0.015em; text-wrap: balance; }

/* Page header */
.sp-lead { color: var(--muted); font-size: 1.05rem; max-width: 62ch; margin: 0 0 1.2rem; }

/* Citations look like a highlighter stroke. */
.stMarkdownBadge { font-weight: 600; border-radius: 4px; padding: 0.05em 0.4em; }

[data-testid="stCaptionContainer"] { color: var(--muted); opacity: 1; }
/* The "AI model" box belongs to the dark sidebar but is drawn outside it. */
[data-testid="stPopoverBody"] { color: #EAF3F1; }
[data-testid="stPopoverBody"] [data-testid="stBaseButton-primary"]:not(:disabled) { color: #0E3233; }
[data-testid="stSidebar"] [data-testid="stCaptionContainer"],
[data-testid="stPopoverBody"] [data-testid="stCaptionContainer"] { color: #C9DBD8; }

/* Sidebar brand and links */
.st-key-nav { margin: 0.6rem 0 0.8rem; }
.st-key-nav a { padding: 0.4rem 0.65rem; border-radius: 8px; }
.sp-brand { font-family: var(--heading); font-weight: 700; font-size: 1.45rem; color: #fff;
  letter-spacing: -0.02em; line-height: 1.1; }
.sp-brand span { background: var(--mark); color: #0E3233; padding: 0 0.18em; border-radius: 3px; }
.sp-status { display: flex; gap: 0.5rem; align-items: center; font-size: 0.9rem; color: #C9DBD8; }
.sp-status i { width: 9px; height: 9px; border-radius: 50%; flex: none; background: #E9A23B; }
.sp-status.on i { background: #7BD3A2; }

/* Figures in a row */
.sp-stats { display: grid; grid-template-columns: repeat(auto-fit, minmax(135px, 1fr)); gap: 0;
  border: 1px solid var(--line); border-radius: 12px; overflow: hidden; background: #fff; }
.sp-stat { padding: 0.9rem 1.1rem; box-shadow: 1px 0 0 var(--line), 0 1px 0 var(--line); }
.sp-stat b { display: block; font-family: var(--heading); font-size: 1.65rem; font-weight: 650;
  line-height: 1.15; color: var(--ink); }
.sp-stat span { color: var(--muted); font-size: 0.9rem; }

/* Flashcard */
.sp-scene { perspective: 1400px; }
.sp-card { min-height: 270px; border-radius: 16px; border: 1px solid var(--line); background: #fff;
  box-shadow: 0 10px 26px -14px rgba(14, 50, 51, 0.35); padding: 1.5rem 1.9rem; display: flex;
  flex-direction: column; justify-content: space-between; gap: 1rem; }
.sp-card.back { background: var(--petrol-soft); border-color: #B9D3D2;
  animation: sp-flip 0.42s cubic-bezier(0.2, 0.7, 0.3, 1); }
.sp-card .side { color: var(--muted); font-size: 0.9rem; display: flex;
  justify-content: space-between; gap: 1rem; }
.sp-card .face { font-family: var(--heading); font-weight: 600; font-size: 1.5rem; line-height: 1.32;
  text-align: center; text-wrap: balance; overflow-wrap: anywhere; white-space: pre-line; }
.sp-card.back .face { font-weight: 500; font-size: 1.28rem; }
.sp-cite { background: var(--mark); color: var(--ink); font-weight: 600; border-radius: 4px;
  padding: 0.05em 0.45em; white-space: nowrap; }
@keyframes sp-flip { from { transform: rotateY(88deg); opacity: 0.4; } to { transform: none; opacity: 1; } }

/* Mastery meters and the flashcard level bar */
.sp-meter { height: 8px; border-radius: 4px; background: #DCE6E4; overflow: hidden; }
.sp-meter div { height: 100%; border-radius: 4px; background: var(--petrol); }
.sp-levels { display: flex; gap: 2px; height: 16px; }
.sp-levels div { min-width: 4px; }
.sp-levels div:first-child { border-radius: 4px 0 0 4px; }
.sp-levels div:last-child { border-radius: 0 4px 4px 0; }
.sp-levels div:only-child { border-radius: 4px; }
.sp-legend { display: flex; flex-wrap: wrap; gap: 0.4rem 1.2rem; margin-top: 0.6rem;
  color: var(--ink); font-size: 0.95rem; }
.sp-legend i { display: inline-block; width: 11px; height: 11px; border-radius: 3px; margin-right: 0.4rem; }

.sp-topic { display: grid; grid-template-columns: minmax(0, 1.5fr) minmax(90px, 1fr) 6.5rem;
  gap: 0.4rem 1.1rem; align-items: center; padding: 0.6rem 0; border-bottom: 1px solid var(--line); }
.sp-topic:last-child { border-bottom: 0; }
.sp-topic small { color: var(--muted); font-size: 0.88rem; }
.sp-topic .value { text-align: right; font-variant-numeric: tabular-nums; }

/* The worked example is a real sequence, so it is numbered. */
.sp-steps { counter-reset: step; list-style: none; margin: 0; padding: 0; }
.sp-steps li { counter-increment: step; position: relative; padding: 0 0 0.85rem 2.5rem; margin: 0; }
.sp-steps li::before { content: counter(step); position: absolute; left: 0; top: 0; width: 1.65rem;
  height: 1.65rem; border-radius: 50%; background: var(--petrol); color: #fff; font-weight: 600;
  display: grid; place-items: center; font-size: 0.9rem; }

@media (max-width: 640px) {
  .stMainBlockContainer { padding-top: 3.2rem; }
  .sp-card { min-height: 230px; padding: 1.1rem 1.2rem; }
  .sp-card .face { font-size: 1.22rem; }
  .sp-topic { grid-template-columns: minmax(0, 1fr) 5.5rem; }
  .sp-topic .sp-meter { grid-column: 1 / -1; grid-row: 2; }
}
@media (prefers-reduced-motion: reduce) { .sp-card.back { animation: none; } }
</style>
"""


def apply_theme() -> None:
    st.html(CSS)
