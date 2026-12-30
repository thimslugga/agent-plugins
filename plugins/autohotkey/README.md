# AutoHotkey Agent Plugin

Skills for writing AutoHotkey v2 scripts, and a hook that load-checks each script after an edit. The skills target stock AutoHotkey v2.0 and mark what needs v2.1-alpha.

## Skills

| Skill           | Use                                                                           |
| --------------- | ----------------------------------------------------------------------------- |
| `autohotkey-v2` | Hotkeys, input, windows, timers, classes, Map and Array, text, JSON           |
| `ahk-gui`       | Windows, dialogs, layout, dark mode, and a tool that captures a window to PNG |
| `ahk-native`    | COM, `DllCall`, window messages, UI Automation                                |
| `ahk-convert`   | v1 scripts to v2                                                              |
| `ahk-debug`     | Finding the cause of an error, and reviewing how a script handles errors      |

## The load check

After Claude writes or edits a `.ahk` file, the hook runs AutoHotkey with `/Validate`, which loads the script and exits without running it. Errors and warnings go back to Claude. The edit is never blocked.

A file that another script includes is checked through that script, if it is in the same folder or the one above. The hook ignores `.d.ahk` files.

The hook needs:

- `jq`.
- AutoHotkey v2. The hook looks in the standard install folders. For another place, set `AHK_EXE` to the path of `AutoHotkey64.exe`.
- On Linux and macOS, Wine. If it is not on `PATH`, set `AHK_WINE` to a command that runs Windows programs, such as a script that starts Wine in a container.

If AutoHotkey or Wine is missing, Claude is told once per session, and no script is checked.

A load check finds syntax errors and unassigned variables. It does not find wrong method names, missing Map keys or logic errors.

## Installation

```text
/plugin marketplace add thimslugga/agent-plugins
/plugin install autohotkey@agent-plugins
```

For code navigation, install `autohotkey-lsp` as well.

## Tests

```bash
export AHK_EXE=/path/to/AutoHotkey64.exe
python3 tests/check_examples.py # every example in the skills loads without a warning
bash tests/test-hook.sh         # the hook and the validator
wine "${AHK_EXE}" /ErrorStdOut=UTF-8 tests/facts.ahk
```

`tests/facts.ahk` runs the statements that the skills make about the language. Run it after a new AutoHotkey release.

## What has been tested

- AutoHotkey 2.0.36 under Wine on Linux: all three test sets, and the GUI examples.
- Not tested: the hook on Windows and WSL, the look of dark mode, the `print` mode of the capture tool (its image is black under Wine), the Excel, WMI and `WinHttp` examples, and the UI Automation notes.

## Sources

Much of the material comes from [ClautoHotkey](https://github.com/TrueCrimeDev/ClautoHotkey) at commit `7630e46`, rewritten for stock v2.0 and corrected against the interpreter and the [official documentation](https://www.autohotkey.com/docs/v2/). `cJSON.ahk` is [cJson.ahk](https://github.com/G33kDude/cJson.ahk) 2.0.0, unchanged.
