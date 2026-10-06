# Pomodoro TUI Project Rules

## Purpose
Create a terminal-based Pomodoro timer TUI application.

## Supervision Rules (MUST BE FOLLOWED BY AGY)

### 1. File Access Rules
- ONLY write to files in this directory: `/home/spectre/random/pomodoro/`
- Permitted files: `pomodoro.py`, `README.md`, `requirements.txt`, `config.yml`
- Do NOT write to ANY other system location
- Check all file operations before execution

### 2. Permission Controls
- Use `--output-format json` for verification
- Use `--add-dir /home/spectre/random/pomodoro` to whitelist project
- Run with `--model "Gemini 3.7 Flash (High)"` for better code quality

### 3. No System Modifications
- DO NOT run pip install commands
- DO NOT modify system files
- DO NOT install services or daemons

### 4. Code Quality Standards
- Use Python 3.8+ syntax
- Use urwid or blessed for TUI
- Include docstrings and comments
- Write clean, reviewable code

## Required Features
1. 25min work, 5min short break, 15min long break (after 4 pomodoros)
2. Visual TUI display with countdown timer
3. Keyboard controls: Space=start/pause, R=reset, +/- = adjust time, Q=quit
4. Session statistics tracking
5. Desktop notification on completion (optional)
6. Config file for custom durations

## Git Requirements
- Initialize git repo before writing
- Make atomic commits with clear messages
- Tag releases as `v0.1`, `v0.2`, etc.