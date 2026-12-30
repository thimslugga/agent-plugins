---
name: ahk-convert
description: >-
  Convert AutoHotkey v1 scripts to v2 and update v2 scripts that still use v1 habits. Use when a script has v1 syntax (MsgBox with a comma, percent signs around variables, Gosub, StringReplace, IfWinActive, ErrorLevel, new ClassName, ComObjCreate, comma-style GUI commands), when AutoHotkey reports that a line does not contain a recognized action, or when the user asks to migrate, upgrade or port to v2. Do NOT use for writing a new script - use autohotkey-v2.
license: MIT
---

# Convert AutoHotkey v1 to v2

Many v1 lines fail to load in v2, which makes them easy to find. The dangerous ones load and do something else.

## Steps

1. Write the result to a new file, so that the user still has the v1 script. In a project under version control, edit it in place.
2. List what the script does: each hotkey, timer, window and file it touches. The converted script must do the same. Done when every label and hotkey is on the list.
3. For a long script, suggest a first pass with the [AHK v2 Script Converter](https://github.com/mmikeww/AHK-v2-script-converter). Review its output like any other code.
4. Read [v1-to-v2.md](references/v1-to-v2.md) and convert from the top down: directives, then functions and labels, then the main code, then windows. Libraries that the script includes need v2 versions. Tell the user about any that have none.
5. Go through "Loads but behaves differently" in that file and check each point against the script.
6. Add `#Requires AutoHotkey v2.0` and load-check until there are no errors and no warnings. Here a warning about an unassigned variable usually means a v1 name, such as `Clipboard` or a removed function.
7. Report what you changed beyond syntax, what you could not convert, and which hotkeys or windows the user should try.

Do not restructure while converting. A script made of functions can stay that way. Offer classes or other cleanup as a separate step.
