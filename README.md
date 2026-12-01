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

## Keyboard Controls

| Key | Action |
|-----|--------|
| `Space` | Start / Pause |
| `R` | Reset (back to Work phase) |
| `+` / `=` | Add 1 minute to current phase |
| `-` | Remove 1 minute from current phase |
| `S` | Skip to next phase |
| `Q` | Quit |

## Session Flow

```
Work (25m) → Short Break (5m) → Work → ... (×4) → Long Break (15m) → Work ...
```

## Configuration

The app reads and writes **only** `~/.config/pomodoro-tui/config.yml`.
There is no config file in this repository — durations and counters come from
the defaults in `PomodoroConfig` until that user-level file exists.
Edit that file, or use `+`/`-` in-app, to customise durations.

## Module Structure

| Class | Responsibility |
|-------|---------------|
| `PomodoroConfig` | Dataclass – all durations and counters |
| `ConfigManager` | Load/save config from YAML |
| `PomodoroTimer` | Timer state machine and the single clock |
| `PomodoroUI` | urwid widget tree |
| `PomodoroApp` | Orchestrator, MainLoop, keyboard handling |
| `HeadlessApp` | Headless runner, prints the clock to stdout |
