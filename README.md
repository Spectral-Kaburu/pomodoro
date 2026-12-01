# 🍅 Pomodoro TUI

A terminal-based Pomodoro timer built with **urwid**.

## Quick Start

```bash
# 1 – create & activate the venv (first time only)
python3 -m venv .venv
source .venv/bin/activate

# 2 – install dependencies
pip install -r requirements.txt

# 3 – run
python pomodoro.py
```

## CLI Options

| Flag | Action |
|------|--------|
| `-H`, `--headless` | Run without the urwid UI — prints the countdown to stdout |
| `-m`, `--mode <1\|2\|3>` | Start in a preset mode: `1` Pomodoro, `2` Deep Work, `3` Burst |

```bash
python pomodoro.py                       # interactive TUI
python pomodoro.py -H -m 2               # headless, Deep Work preset
```

## Keyboard Controls

| Key | Action |
|-----|--------|
| `Space` | Start / Pause |
| `R` | Reset (back to Work phase) |
| `+` / `=` | Add 1 minute to current phase |
| `-` | Remove 1 minute from current phase |
| `S` | Skip to next phase |
| `1` / `2` / `3` | Switch mode — 🍅 Pomodoro (25/5/15), 🧠 Deep Work (90/20/30), ⚡ Burst (10/2/10) |
| `Q` | Quit |

`R` also clears the day's completed-pomodoro counter along with the cycle.

## Session Flow

```
Work (25m) → Short Break (5m) → Work → ... (×4) → Long Break (15m) → Work ...
```

## Configuration

The app reads and writes **only** `~/.config/pomodoro-tui/config.yml`.
There is no config file in this repository — durations and counters come from
the defaults in `PomodoroConfig` until that user-level file exists.
Edit that file, or use `+`/`-` in-app to customise durations.
`S` skips the current phase; `R` resets the cycle (and clears today's count).
Durations are clamped to a 1-minute minimum; `+`/`-` changes are saved immediately.

## Module Structure

`main()` parses the flags above and selects the runner.

| Class | Responsibility |
|-------|---------------|
| `PomodoroConfig` | Dataclass – all durations and counters |
| `ConfigManager` | Load/save config from YAML |
| `PomodoroTimer` | Timer state machine and the single clock |
| `PomodoroUI` | urwid widget tree |
| `PomodoroApp` | Orchestrator, MainLoop, keyboard handling |
| `HeadlessApp` | Headless runner, prints the clock to stdout |
