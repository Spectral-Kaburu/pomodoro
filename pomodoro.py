#!/usr/bin/env python3
"""
Pomodoro TUI Timer
==================
A terminal-based Pomodoro technique timer with interactive display.

Features
--------
- 25 min work sessions, 5 min short breaks, 15 min long breaks
- Auto-cycle after 4 pomodoros (long break)
- Keyboard controls: Space=start/pause, R=reset, +/- = adjust time, Q=quit, S=skip
- Session statistics
- Desktop notifications (if notify-send available)
- Config file persistence (~/.config/pomodoro-tui/config.yml)

Modules (classes)
-----------------
PomodoroConfig   – plain dataclass holding all durations and counters
ConfigManager    – load/save PomodoroConfig from/to YAML
PomodoroTimer    – timer state machine plus the single clock (no UI, no urwid)
PomodoroUI       – urwid widget construction and display updates
PomodoroApp      – wires everything together, owns the MainLoop
"""

import argparse
import signal
import subprocess
import sys
import time
from dataclasses import dataclass, asdict, fields
from pathlib import Path
from typing import Optional

import urwid
import yaml

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

CONFIG_PATH: Path = Path.home() / ".config" / "pomodoro-tui" / "config.yml"

TICK_INTERVAL: float = 1.0  # seconds between timer decrements


# ---------------------------------------------------------------------------
# 1. Data model
# ---------------------------------------------------------------------------

@dataclass
class PomodoroConfig:
    """All user-configurable durations and persistent session counters.

    All durations are in **seconds**.
    """

    work_duration: int = 1500    # 25 minutes
    short_break: int = 300       # 5 minutes
    long_break: int = 900        # 15 minutes
    total_pomodoros: int = 0     # lifetime counter
    completed_today: int = 0     # resets on reset()


# ---------------------------------------------------------------------------
# 2. Configuration manager
# ---------------------------------------------------------------------------

class ConfigManager:
    """Loads and saves :class:`PomodoroConfig` to a YAML file.

    Unknown YAML keys are silently ignored so that old config files do not
    cause crashes when the dataclass fields change.
    """

    def __init__(self, config_path: Path = CONFIG_PATH) -> None:
        self.config_path = config_path
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        self.config: PomodoroConfig = self._load()

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _load(self) -> PomodoroConfig:
        """Return a :class:`PomodoroConfig` from disk, or defaults."""
        if not self.config_path.exists():
            return PomodoroConfig()

        try:
            with open(self.config_path, "r", encoding="utf-8") as fh:
                raw = yaml.safe_load(fh) or {}

            # BUG FIX: filter unknown keys so **raw never raises TypeError
            valid_keys = {f.name for f in fields(PomodoroConfig)}
            filtered = {k: v for k, v in raw.items() if k in valid_keys}
            return PomodoroConfig(**filtered)

        except Exception:
            # Corrupted file → fall back to defaults
            return PomodoroConfig()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def save(self) -> None:
        """Persist the current config to disk."""
        with open(self.config_path, "w", encoding="utf-8") as fh:
            yaml.dump(asdict(self.config), fh, default_flow_style=False)


# ---------------------------------------------------------------------------
# 3. Timer logic & clock
# ---------------------------------------------------------------------------

class PomodoroTimer:
    """Timer state machine and the single clock — no urwid dependency.

    Phase transitions
    -----------------
    Work → Short Break  (pomodoro_count < 4)
    Work → Long Break   (pomodoro_count == 4, then resets to 0)
    Short Break → Work
    Long Break → Work

    Modes
    -----
    1 · Pomodoro   — classic 25 / 5 / 15 min  (default)
    2 · Deep Work  — long focused blocks 90 / 20 / 30 min
    3 · Burst      — rapid fire sprints  10 / 2 / 10 min
    """

    PHASE_WORK: str = "Work"
    PHASE_SHORT_BREAK: str = "Short Break"
    PHASE_LONG_BREAK: str = "Long Break"

    # Each mode defines work / short_break / long_break in seconds,
    # a short label shown in the UI, and a description for the help row.
    MODES: dict = {
        "1": {
            "label":       "🍅 Pomodoro",
            "desc":        "Classic  25 min work · 5 min break · 15 min long break",
            "work":        1500,
            "short_break": 300,
            "long_break":  900,
        },
        "2": {
            "label":       "🧠 Deep Work",
            "desc":        "Deep focus  90 min work · 20 min break · 30 min long break",
            "work":        5400,
            "short_break": 1200,
            "long_break":  1800,
        },
        "3": {
            "label":       "⚡ Burst",
            "desc":        "Rapid sprints  10 min work · 2 min break · 10 min long break",
            "work":        600,
            "short_break": 120,
            "long_break":  600,
        },
    }

    def __init__(self, config_mgr: ConfigManager) -> None:
        # BUG FIX: keep a reference to ConfigManager (not just .config)
        # so that self.save() routes to the manager, not the dataclass.
        self._config_mgr: ConfigManager = config_mgr
        self.config: PomodoroConfig = config_mgr.config

        self.current_mode: str = "1"          # default → Pomodoro
        self.phase: str = self.PHASE_WORK
        self.remaining_time: int = self.config.work_duration
        self.pomodoro_count: int = 0
        self.is_running: bool = False
        self.notify_available: bool = self._check_notify()

    # ------------------------------------------------------------------
    # Desktop notifications
    # ------------------------------------------------------------------

    def _check_notify(self) -> bool:
        """Return True if ``notify-send`` is on PATH."""
        try:
            subprocess.run(
                ["which", "notify-send"],
                check=True,
                capture_output=True,
            )
            return True
        except (subprocess.CalledProcessError, FileNotFoundError):
            return False

    def _send_notification(self, title: str, message: str) -> None:
        """Fire a desktop notification (best-effort)."""
        if not self.notify_available:
            return
        try:
            subprocess.run(["notify-send", title, message], check=False)
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Terminal bell
    # ------------------------------------------------------------------

    def _bell(self) -> None:
        """Ring the terminal bell."""
        sys.stdout.write("\a")
        sys.stdout.flush()

    # ------------------------------------------------------------------
    # Timer controls
    # ------------------------------------------------------------------

    def start(self) -> None:
        """Start (or resume) the timer."""
        self.is_running = True

    def pause(self) -> None:
        """Pause the timer."""
        self.is_running = False

    def reset(self) -> None:
        """Reset timer back to the start of a Work phase."""
        self.is_running = False
        self.pomodoro_count = 0
        self.config.completed_today = 0
        self.phase = self.PHASE_WORK
        self.remaining_time = self.config.work_duration
        self._save()

    def switch_mode(self, mode_key: str) -> None:
        """Switch to a preset mode and reset the timer.

        ``mode_key`` must be one of the keys in :attr:`MODES` (``'1'``, ``'2'``, ``'3'``).
        Loads the preset durations into config, resets everything back to
        the Work phase, and saves.
        """
        mode = self.MODES.get(mode_key)
        if mode is None:
            return

        self.current_mode = mode_key
        self.is_running = False
        self.pomodoro_count = 0

        # Load preset durations
        self.config.work_duration  = mode["work"]
        self.config.short_break    = mode["short_break"]
        self.config.long_break     = mode["long_break"]

        # Reset to start of Work phase
        self.phase = self.PHASE_WORK
        self.remaining_time = self.config.work_duration
        self._save()

    def skip(self) -> None:
        """Skip the current phase and move to the next."""
        self._advance_phase()

    # ------------------------------------------------------------------
    # Time adjustment
    # ------------------------------------------------------------------

    def adjust_time(self, delta: int) -> None:
        """Adjust the *current phase* duration by ``delta`` seconds.

        The remaining time for the active phase is also updated so the
        change is immediately visible.  Minimum is 60 s (1 minute).
        """
        if self.phase == self.PHASE_WORK:
            self.config.work_duration = max(60, self.config.work_duration + delta)
            self.remaining_time = max(60, self.remaining_time + delta)
        elif self.phase == self.PHASE_SHORT_BREAK:
            self.config.short_break = max(60, self.config.short_break + delta)
            self.remaining_time = max(60, self.remaining_time + delta)
        elif self.phase == self.PHASE_LONG_BREAK:
            self.config.long_break = max(60, self.config.long_break + delta)
            self.remaining_time = max(60, self.remaining_time + delta)
        self._save()

    # ------------------------------------------------------------------
    # Phase transition
    # ------------------------------------------------------------------

    def _advance_phase(self) -> None:
        """Move to the next phase according to the Pomodoro sequence."""
        if self.phase == self.PHASE_WORK:
            self.pomodoro_count += 1
            self.config.completed_today += 1
            self.config.total_pomodoros += 1

            if self.pomodoro_count >= 4:
                self.phase = self.PHASE_LONG_BREAK
                self.remaining_time = self.config.long_break
            else:
                self.phase = self.PHASE_SHORT_BREAK
                self.remaining_time = self.config.short_break

        elif self.phase == self.PHASE_SHORT_BREAK:
            self.phase = self.PHASE_WORK
            self.remaining_time = self.config.work_duration

        elif self.phase == self.PHASE_LONG_BREAK:
            # Long break done → restart the 4-pomodoro cycle
            self.pomodoro_count = 0
            self.phase = self.PHASE_WORK
            self.remaining_time = self.config.work_duration

        self._save()

    def next_phase_name(self) -> str:
        """Return the *name* of the phase that comes after the current one.

        BUG FIX: this method belongs on PomodoroTimer, not PomodoroApp,
        and must also handle the Long Break → Work transition.
        """
        if self.phase == self.PHASE_WORK:
            if self.pomodoro_count + 1 >= 4:
                return self.PHASE_LONG_BREAK
            return self.PHASE_SHORT_BREAK
        return self.PHASE_WORK

    # ------------------------------------------------------------------
    # Clock
    # ------------------------------------------------------------------

    def tick(self) -> Optional[str]:
        """Advance the timer by one second (:data:`TICK_INTERVAL`).

        This is the single clock for every display layer: it decrements
        :attr:`remaining_time` while running and, on reaching zero, rings
        the bell, fires the desktop notification, advances to the next
        phase (which persists state) and returns an event tag so the
        caller can update its own display.

        Returns
        ------
        ``"phase_change"``
            When a phase transition just happened.
        ``None``
            When the timer is paused or simply still counting down.

        The display layer owns its own rendering — this method never
        prints and never touches urwid.
        """
        if not self.is_running:
            return None

        if self.remaining_time > 0:
            self.remaining_time -= 1

        if self.remaining_time <= 0:
            self._bell()
            self._send_notification(
                "Pomodoro Complete",
                f"Time for {self.next_phase_name()}!",
            )
            self._advance_phase()
            return "phase_change"

        return None

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _save(self) -> None:
        """Route save through ConfigManager (not the bare dataclass)."""
        self._config_mgr.save()


# ---------------------------------------------------------------------------
# 4. TUI – urwid widgets
# ---------------------------------------------------------------------------

class PomodoroUI:
    """Builds and owns all urwid widgets.

    The widget tree is:
        Frame
          └─ ListBox (box widget – required by Frame)
               └─ SimpleListWalker
                    ├─ title Text
                    ├─ Divider
                    ├─ phase_display Text
                    ├─ timer_display Text
                    ├─ count_display Text
                    ├─ Divider
                    ├─ stats_display Text
                    ├─ Divider
                    ├─ warning Text
                    ├─ Divider
                    └─ instructions Text

    BUG FIX: ``urwid.VBox`` does not exist.  The correct approach is
    ``urwid.ListBox(urwid.SimpleListWalker([...]))``.

    BUG FIX: ``urwid.Frame(body)`` requires a *box* widget for ``body``.
    ``ListBox`` is a box widget; plain ``Pile``/flow widgets are not.

    BUG FIX: ``urwid.Frame(focus_section=...)`` is not a valid kwarg.
    """

    PALETTE = [
        # (name, foreground, background, mono)
        # Unified black background — vivid foregrounds pop cleanly
        ("header",      "light cyan",    "black", "bold"),
        ("phase_work",  "light red",     "black", "bold"),
        ("phase_break", "light green",   "black", "bold"),
        ("phase_long",  "yellow",        "black", "bold"),
        ("count",       "light magenta", "black", "bold"),
        ("stats",       "light cyan",    "black", ""),
        ("footer",      "light gray",    "black", "bold"),
        ("paused",      "yellow",        "black", "bold"),
    ]

    def __init__(self, timer: PomodoroTimer) -> None:
        self.timer = timer
        self._build_ui()

    # ------------------------------------------------------------------
    # Widget construction
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        """Construct the full widget tree."""
        self.title = urwid.Text(("header", " 🍅  Pomodoro Timer  🍅 "), align="center")

        self.mode_display   = urwid.Text("", align="center")
        self.phase_display  = urwid.Text("", align="center")
        self.timer_display  = urwid.Text("", align="center")
        self.count_display  = urwid.Text("", align="center")
        self.stats_display  = urwid.Text("", align="center")
        self.warning        = urwid.Text("", align="center")

        # Two-line help block — modes on top, controls below
        self.mode_keys_row = urwid.Text(
            ("footer",
             "  Switch mode →  1: 🍅 Pomodoro (25/5/15)   "
             "2: 🧠 Deep Work (90/20/30)   "
             "3: ⚡ Burst (10/2/10)  "),
            align="center",
        )
        self.controls_row = urwid.Text(
            ("footer",
             "  Space: Start / Pause   R: Reset   "
             "+/-: Adjust 1 min   S: Skip phase   Q: Quit  "),
            align="center",
        )

        sep   = urwid.Divider("─")
        blank = urwid.Divider()

        pile = urwid.Pile([
            blank,
            self.title,
            self.mode_display,
            sep,
            blank,
            self.phase_display,
            self.timer_display,
            self.count_display,
            blank,
            sep,
            self.stats_display,
            sep,
            blank,
            self.warning,
            blank,
            sep,
            self.mode_keys_row,
            self.controls_row,
            sep,
        ])

        # BUG FIX: urwid.Frame needs a box widget – wrap Pile in a Filler
        self.frame = urwid.Frame(urwid.Filler(pile, valign="top"))

    # ------------------------------------------------------------------
    # Display updates
    # ------------------------------------------------------------------

    def update_display(self) -> None:
        """Refresh all dynamic widgets from the current timer state."""
        mins, secs = divmod(self.timer.remaining_time, 60)
        time_str = f"{mins:02d}:{secs:02d}"

        # Active mode label + description
        mode = PomodoroTimer.MODES.get(self.timer.current_mode, {})
        self.mode_display.set_text(
            ("count", f"  {mode.get('label', '')}  —  {mode.get('desc', '')}  ")
        )

        # Phase colour
        phase_styles = {
            PomodoroTimer.PHASE_WORK:        "phase_work",
            PomodoroTimer.PHASE_LONG_BREAK:  "phase_long",
            PomodoroTimer.PHASE_SHORT_BREAK: "phase_break",
        }
        phase_style = phase_styles.get(self.timer.phase, "phase_break")

        self.phase_display.set_text((phase_style, f"[ {self.timer.phase} ]"))
        self.timer_display.set_text(("header", f"  {time_str}  "))

        count_text = f"Pomodoro  {self.timer.pomodoro_count} / 4"
        self.count_display.set_text(("count", count_text))

        stats = (
            f"Completed today: {self.timer.config.completed_today}   "
            f"Work: {self.timer.config.work_duration // 60}m   "
            f"Break: {self.timer.config.short_break // 60}m   "
            f"Long: {self.timer.config.long_break // 60}m   "
            f"Total: {self.timer.config.total_pomodoros}"
        )
        self.stats_display.set_text(("stats", stats))

    def show_warning(self, msg: str) -> None:
        """Display a highlighted warning / status message."""
        self.warning.set_text(("paused", f"  {msg}  "))

    def clear_warning(self) -> None:
        """Remove any warning message."""
        self.warning.set_text("")


# ---------------------------------------------------------------------------
# 5. Application orchestrator
# ---------------------------------------------------------------------------

class PomodoroApp:
    """Wires ConfigManager, PomodoroTimer, PomodoroUI, and urwid.MainLoop.

    Tick scheduling
    ---------------
    urwid.MainLoop has no ``call_later`` or ``timeout`` constructor param.

    BUG FIX: use ``loop.set_alarm_in(TICK_INTERVAL, callback)`` to schedule
    the next tick.  Each invocation of ``_on_tick`` re-arms the alarm so the
    timer counts down continuously while ``timer.is_running`` is True.

    BUG FIX: ``urwid.MainLoop(..., timeout=1)`` is not valid.  Removed.
    """

    def __init__(self, timer: Optional[PomodoroTimer] = None) -> None:
        if timer is None:
            self.config_mgr = ConfigManager(CONFIG_PATH)
            self.timer = PomodoroTimer(self.config_mgr)
        else:
            self.timer = timer
            self.config_mgr = timer._config_mgr
            
        self.ui = PomodoroUI(self.timer)
        self.mainloop: Optional[urwid.MainLoop] = None
        self._alarm_handle = None  # urwid alarm handle

    # ------------------------------------------------------------------
    # Tick / alarm
    # ------------------------------------------------------------------

    def _on_tick(self, loop: urwid.MainLoop, _user_data) -> None:
        """Called every second by the urwid alarm system.

        The clock lives in :meth:`PomodoroTimer.tick`; this callback only
        maps its event tag onto the widget display.
        """
        if self.timer.tick() == "phase_change":
            self.ui.clear_warning()

        # Refresh unconditionally: adjustments (+/-), skips and mode switches
        # mutate remaining_time outside the clock, so a paused timer must
        # still re-render for those changes to become visible.
        self.ui.update_display()

        # Re-arm the alarm for the next tick
        self._alarm_handle = loop.set_alarm_in(TICK_INTERVAL, self._on_tick)

    def _start_ticking(self) -> None:
        """Arm the alarm if not already running."""
        if self._alarm_handle is None and self.mainloop is not None:
            self._alarm_handle = self.mainloop.set_alarm_in(
                TICK_INTERVAL, self._on_tick
            )

    def _stop_ticking(self) -> None:
        """Cancel any pending alarm."""
        if self._alarm_handle is not None and self.mainloop is not None:
            self.mainloop.remove_alarm(self._alarm_handle)
            self._alarm_handle = None

    # ------------------------------------------------------------------
    # Keyboard handling
    # ------------------------------------------------------------------

    def handle_key(self, key: str) -> None:
        """Dispatch a keypress to the appropriate timer action."""
        if key == " ":
            if self.timer.is_running:
                self.timer.pause()
                self.ui.show_warning("⏸  Paused — press Space to resume")
            else:
                self.timer.start()
                self.ui.clear_warning()
                self._start_ticking()

        elif key in ("r", "R"):
            self._stop_ticking()
            self.timer.reset()
            self.ui.clear_warning()
            self.ui.update_display()

        elif key in ("1", "2", "3"):
            # Switch focus mode — resets timer into the chosen preset
            self._stop_ticking()
            self.timer.switch_mode(key)
            self.ui.clear_warning()
            self.ui.update_display()
            mode = PomodoroTimer.MODES[key]
            self.ui.show_warning(f"Switched to {mode['label']} — press Space to start")

        elif key in ("q", "Q"):
            raise urwid.ExitMainLoop()

        elif key in ("+", "="):
            self.timer.adjust_time(60)
            self.ui.update_display()

        elif key == "-":
            self.timer.adjust_time(-60)
            self.ui.update_display()

        elif key in ("s", "S"):
            self.timer.skip()
            self.ui.update_display()

    # ------------------------------------------------------------------
    # Application entry point
    # ------------------------------------------------------------------

    def run(self) -> None:
        """Initialise the urwid MainLoop and start the event loop."""
        self.ui.update_display()

        self.mainloop = urwid.MainLoop(
            self.ui.frame,
            palette=PomodoroUI.PALETTE,
            unhandled_input=self.handle_key,
        )

        # Graceful Ctrl+C
        def _sigint_handler(signum, frame):
            raise urwid.ExitMainLoop()

        signal.signal(signal.SIGINT, _sigint_handler)

        # Arm the first tick so the display refreshes every second even
        # while paused (so remaining_time shows correctly after adjustments)
        self._start_ticking()

        try:
            self.mainloop.run()
        except urwid.ExitMainLoop:
            pass
        finally:
            self.config_mgr.save()


# ---------------------------------------------------------------------------
# 6. Headless Orchestrator
# ---------------------------------------------------------------------------

class HeadlessApp:
    """Runs the timer without urwid in the terminal."""
    
    def __init__(self, timer: PomodoroTimer) -> None:
        self.timer = timer

    def run(self) -> None:
        mode_label = PomodoroTimer.MODES.get(self.timer.current_mode, {}).get("label", "Unknown")
        print(f"Starting headless mode: {mode_label}")
        print("Press Ctrl+C to save and exit.\n")
        self.timer.start()
        
        def _sigint_handler(signum, frame):
            print("\nExiting...")
            self.timer._save()
            sys.exit(0)
            
        signal.signal(signal.SIGINT, _sigint_handler)
        
        try:
            while True:
                if self.timer.tick() == "phase_change":
                    print(f"\nPhase change! Now in: {self.timer.phase}")

                # Print progress on the same line
                mins, secs = divmod(self.timer.remaining_time, 60)
                sys.stdout.write(f"\r[{self.timer.phase}] {mins:02d}:{secs:02d} remaining (Pomodoro {self.timer.pomodoro_count}/4)   ")
                sys.stdout.flush()

                time.sleep(TICK_INTERVAL)
        except KeyboardInterrupt:
            pass
        finally:
            self.timer._save()
            print("\nExited.")

# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    """Create and run the Pomodoro application."""
    parser = argparse.ArgumentParser(description="Pomodoro TUI Timer")
    parser.add_argument("-H", "--headless", action="store_true", help="Run without UI")
    parser.add_argument("-m", "--mode", choices=["1", "2", "3"], default=None, help="Timer mode (1: Pomodoro, 2: Deep Work, 3: Burst)")
    args = parser.parse_args()

    config_mgr = ConfigManager(CONFIG_PATH)
    timer = PomodoroTimer(config_mgr)
    
    if args.mode:
        timer.switch_mode(args.mode)
        
    if args.headless:
        app = HeadlessApp(timer)
    else:
        app = PomodoroApp(timer)
        
    app.run()


if __name__ == "__main__":
    main()