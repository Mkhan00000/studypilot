"""The small amount of CSS that .streamlit/config.toml cannot express."""

import streamlit as st

CSS = """
<style>
:root {
  /* Mixed from the text colour, so they fit light and dark mode by themselves. */
  --muted: color-mix(in srgb, currentColor 72%, transparent);
  --line: color-mix(in srgb, currentColor 18%, transparent);
  /* Mid-tones that are easy to see on both white and near-black. */
  --petrol: #2B8A88; --petrol-soft: color-mix(in srgb, var(--petrol) 15%, transparent);
  --mark: #FFE680; --on-mark: #14282B;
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

/* Dark mode switch. It works Streamlit's own menu, which stays out of sight. */
[data-testid="stHeader"] { background: transparent; pointer-events: none; }
[data-testid="stHeader"] [data-testid="stExpandSidebarButton"] { pointer-events: auto; }
[data-testid="stMainMenu"], .sp-switching [data-testid="stMainMenuPopover"] { visibility: hidden; }
.sp-switch { display: flex; gap: 0.6rem; align-items: center; padding: 0.3rem 0; border: 0;
  background: none; color: #EAF3F1; font: inherit; font-size: 0.95rem; cursor: pointer; }
.sp-switch i { width: 38px; height: 22px; border-radius: 11px; background: #54706F; position: relative;
  flex: none; transition: background 0.15s; }
.sp-switch i::after { content: ""; position: absolute; left: 3px; top: 3px; width: 16px; height: 16px;
  border-radius: 50%; background: #fff; transition: transform 0.15s; }
.sp-switch[aria-checked="true"] i { background: var(--mark); }
.sp-switch[aria-checked="true"] i::after { transform: translateX(16px); background: #0E3233; }
.sp-switch:focus-visible { outline: 2px solid var(--mark); outline-offset: 3px; border-radius: 6px; }

/* The demo's guide */
.st-key-demo_bar { background: var(--petrol-soft); border-radius: 12px; padding: 0.55rem 1rem; }
.sp-tour { margin: 0; }
@media (min-width: 900px) { .st-key-demo_bar { flex-wrap: nowrap; }  /* one line */
  .st-key-demo_bar button { white-space: nowrap; } }
.st-key-demo_stops a { padding-left: 0; }
.sp-tour b { margin-right: 0.5rem; }

/* Figures in a row */
.sp-stats { display: grid; grid-template-columns: repeat(auto-fit, minmax(135px, 1fr)); gap: 0;
  border: 1px solid var(--line); border-radius: 12px; overflow: hidden; }
.sp-stat { padding: 0.9rem 1.1rem; box-shadow: 1px 0 0 var(--line), 0 1px 0 var(--line); }
.sp-stat b { display: block; font-family: var(--heading); font-size: 1.65rem; font-weight: 650;
  line-height: 1.15; }
.sp-stat span { color: var(--muted); font-size: 0.9rem; }

/* Countdown */
.sp-timer { display: flex; flex-wrap: wrap; gap: 0.3rem 1rem; align-items: center; }
.sp-timer b { font-family: var(--heading); font-size: 1.65rem; font-variant-numeric: tabular-nums; }
.sp-timer span { color: var(--muted); }
.sp-timer button { font: inherit; font-size: 0.95rem; color: inherit; background: none; cursor: pointer;
  border: 1px solid var(--line); border-radius: 10px; padding: 0.35rem 1rem; }
.sp-timer button:hover, .sp-timer button:focus-visible { border-color: var(--petrol); }

/* Flashcard */
.sp-scene { perspective: 1400px; }
.sp-card { min-height: 270px; border-radius: 16px; border: 1px solid var(--line);
  box-shadow: 0 10px 26px -14px rgba(14, 50, 51, 0.35); padding: 1.5rem 1.9rem; display: flex;
  flex-direction: column; justify-content: space-between; gap: 1rem; }
.sp-card.back { background: var(--petrol-soft); border-color: var(--petrol);
  animation: sp-flip 0.42s cubic-bezier(0.2, 0.7, 0.3, 1); }
.sp-card .side { color: var(--muted); font-size: 0.9rem; display: flex;
  justify-content: space-between; gap: 1rem; }
.sp-card .face { font-family: var(--heading); font-weight: 600; font-size: 1.5rem; line-height: 1.32;
  text-align: center; text-wrap: balance; overflow-wrap: anywhere; white-space: pre-line; }
.sp-card.back .face { font-weight: 500; font-size: 1.28rem; }
.sp-cite { background: var(--mark); color: var(--on-mark); font-weight: 600; border-radius: 4px;
  padding: 0.05em 0.45em; white-space: nowrap; }
@keyframes sp-flip { from { transform: rotateY(88deg); opacity: 0.4; } to { transform: none; opacity: 1; } }

.sp-keys { margin: 0; color: var(--muted); font-size: 0.9rem; }
.sp-keys kbd { font: inherit; border: 1px solid var(--line); border-radius: 5px; padding: 0 0.4em;
  margin-left: 0.7em; }
@media (hover: none) { .sp-keys { display: none; } }  /* phones have no keyboard */

/* Mastery meters and the flashcard level bar */
.sp-meter { height: 8px; border-radius: 4px; background: var(--line); overflow: hidden; }
.sp-meter div { height: 100%; border-radius: 4px; background: var(--petrol); }
.sp-levels { display: flex; gap: 2px; height: 16px; }
.sp-levels div { min-width: 4px; }
.sp-levels div:first-child { border-radius: 4px 0 0 4px; }
.sp-levels div:last-child { border-radius: 0 4px 4px 0; }
.sp-levels div:only-child { border-radius: 4px; }
.sp-legend { display: flex; flex-wrap: wrap; gap: 0.4rem 1.2rem; margin-top: 0.6rem;
  font-size: 0.95rem; }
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
  height: 1.65rem; border-radius: 50%; background: #0B5C5E; color: #fff; font-weight: 600;
  display: grid; place-items: center; font-size: 0.9rem; }

@media (max-width: 640px) {
  .stMainBlockContainer { padding-top: 3.2rem; }
  .sp-card { min-height: 230px; padding: 1.1rem 1.2rem; }
  .sp-card .face { font-size: 1.22rem; }
  .sp-topic { grid-template-columns: minmax(0, 1fr) 5.5rem; }
  .sp-topic .sp-meter { grid-column: 1 / -1; grid-row: 2; }
}
@media (prefers-reduced-motion: reduce) { .sp-card.back { animation: none; }
  .sp-switch i, .sp-switch i::after { transition: none; } }
</style>
"""

# Streamlit has light and dark mode, but its own switch is hidden in the main menu and is
# remembered per page. This button works that menu for the student and copies the choice to
# every page. It runs in the browser, so nothing in the session is lost.
SWITCH = """
<button class="sp-switch" type="button" role="switch" aria-checked="false"><i></i>Dark mode</button>
<script>
(() => {
  const button = [...document.querySelectorAll('.sp-switch')].pop();
  if (!button || button.dataset.ready) return;
  button.dataset.ready = 'yes';
  const app = document.querySelector('.stApp');
  const isDark = () => {
    const [r, g, b] = getComputedStyle(app).backgroundColor.match(/[\\d.]+/g).map(Number);
    return 0.299 * r + 0.587 * g + 0.114 * b < 128;
  };
  const show = () => button.setAttribute('aria-checked', String(isDark()));
  const appears = async (selector) => {
    for (let tries = 0; tries < 60; tries++) {
      const found = document.querySelector(selector);
      if (found) return found;
      await new Promise((done) => setTimeout(done, 25));
    }
  };
  const remember = (name) => {
    localStorage.setItem('sp-theme', name);
    const keys = Object.keys(localStorage).filter((key) => key.startsWith('stActiveTheme-'));
    const version = (keys[0] || '-v2').split('-').pop();
    const paths = [...document.querySelectorAll('.st-key-nav a')].map((a) => new URL(a.href).pathname);
    for (const path of new Set([location.pathname, ...paths])) {
      localStorage.setItem(`stActiveTheme-${path}-${version}`, JSON.stringify(name));
    }
  };
  button.addEventListener('click', async () => {
    const name = isDark() ? 'Light' : 'Dark';
    document.documentElement.classList.add('sp-switching');
    const menu = document.querySelector('[data-testid="stMainMenu"] button, [data-testid="stMainMenuButton"]');
    menu?.click();
    const choice = await appears(`[data-testid="stMainMenuItem-theme-${name}"]`);
    choice?.click();
    remember(name);
    if (document.querySelector('[data-testid^="stMainMenuItem"]')) menu.click();
    document.documentElement.classList.remove('sp-switching');
    if (!choice) location.reload();  // a future Streamlit may rename the menu
    button.focus();
  });
  new MutationObserver(show).observe(app, { attributes: true, attributeFilter: ['class'] });
  show();
  const saved = localStorage.getItem('sp-theme');  // a page added later has no choice yet
  if (saved && saved !== (isDark() ? 'Dark' : 'Light')) button.click();
})();
</script>
"""


def apply_theme() -> None:
    st.html(CSS)


def dark_mode_switch() -> None:
    st.html(SWITCH, unsafe_allow_javascript=True)
