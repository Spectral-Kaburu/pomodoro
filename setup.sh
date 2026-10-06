#!/usr/bin/env bash
set -e

# Get the absolute path to the repository directory
REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BIN_DIR="$HOME/.local/bin"
BIN_FILE="$BIN_DIR/pomodoro"

# Ensure the bin directory exists
mkdir -p "$BIN_DIR"

echo "Installing pomodoro wrapper to $BIN_FILE..."

# Create the wrapper script
cat <<EOF > "$BIN_FILE"
#!/usr/bin/env bash
# Wrapper to run the Pomodoro TUI timer from anywhere

# Check for the local virtual environment first
if [ -f "$REPO_DIR/.venv/bin/python3" ]; then
    PYTHON_EXEC="$REPO_DIR/.venv/bin/python3"
else
    PYTHON_EXEC="python3"
fi

# Execute the python script, passing along any arguments (like -H or -m)
exec "\$PYTHON_EXEC" "$REPO_DIR/pomodoro.py" "\$@"
EOF

# Make the wrapper executable
chmod +x "$BIN_FILE"

echo "✅ Successfully created executable at: $BIN_FILE"
echo "You can now run 'pomodoro' from anywhere in your terminal."
echo "Note: Ensure $BIN_DIR is in your system \$PATH."
