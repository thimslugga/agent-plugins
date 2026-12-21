#!/bin/bash
set -e

# PreToolUse Hook - Write Safety Check
# Prevents accidental overwrites of key files

TOOL_NAME="$1"
FILE_PATH="$2"

# Only run for Write tool
if [[ "$TOOL_NAME" != "Write" ]]; then
    exit 0
fi

# Protected files - should never be overwritten without explicit user request
PROTECTED_FILES=(
    ".env"
    ".env.local"
    ".env.production"
    ".env.prod"
)

for protected in "${PROTECTED_FILES[@]}"; do
    if [[ "$FILE_PATH" == *"$protected"* ]]; then
        echo "⚠️  WARNING: Attempting to write to protected file: $FILE_PATH"
        echo "This file should rarely be modified. Proceeding with caution..."
        # Allow but warn - don't block
    fi
done

exit 0
