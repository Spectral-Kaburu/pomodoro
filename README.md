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

The app persists settings to `~/.config/pomodoro-tui/config.yml`.
Edit that file (or use `+`/`-` in-app) to customise durations.

## Module Structure

| Class | Responsibility |
|-------|---------------|
| `PomodoroConfig` | Dataclass – all durations and counters |
| `ConfigManager` | Load/save config from YAML |
| `PomodoroTimer` | Pure timer state machine |
| `PomodoroUI` | urwid widget tree |
| `PomodoroApp` | Orchestrator, MainLoop, keyboard handling |
