---
name: apple-notes
description: >-
  Create, view, edit, delete, search, move, or export Apple Notes via the memo CLI on macOS.
---

# Apple Notes CLI

Create, view, edit, delete, search, move Apple Notes between folders, and export to HTML/Markdown.

## When to Use

Use when:

- Use `memo` CLI i.e. `memo notes` to manage Apple Notes directly from the terminal.

## Setup

### Prerequisites

- macOS-only
- Requires `Apple Notes.app` to be accessible
- For automation, grant permissions in `System Settings > Privacy & Security > Automation`
- If prompted, grant Automation access to `Notes.app`

### memo CLI Installation

Install the `memo` CLI via Homebrew or Python pip.

Install (Homebrew): 

```zsh
brew tap antoniorodr/memo && brew install antoniorodr/memo/memo
```

Manual Install via Python pip:

```zsh
git clone https://github.com/antoniorodr/memo memo
# after cloning the repo
cd memo && python3 -m pip install .
```

## memo CLI Usage

Use `memo` CLI i.e. `memo notes` to manage Apple Notes directly from the terminal.

### View Notes

- List all notes: `memo notes`
- Filter by folder: `memo notes -f "Folder Name"`
- Search notes (fuzzy): `memo notes -s "query"`

### Create Notes

- Add a new note: `memo notes -a`
  - Opens an interactive editor to compose the note.
- Quick add with title: `memo notes -a "Note Title"`

### Edit Notes

- Edit existing note: `memo notes -e`
  - Interactive selection of note to edit.

### Delete Notes

- Delete a note: `memo notes -d`
  - Interactive selection of note to delete.

### Move Notes

- Move note to folder: `memo notes -m`
  - Interactive selection of note and destination folder.

### Export Notes

- Export to HTML/Markdown: `memo notes -ex`
  - Exports selected note; uses Mistune for markdown processing.

### Limitations

- Cannot edit notes containing images or attachments.
- Interactive prompts may require terminal access.
