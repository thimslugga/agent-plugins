# Hotkeys, input and windows

## Contents

- Hotkeys
- Sending input
- Windows and controls
- Waiting and timers
- Running programs
- Elevation

## Hotkeys

```ahk
#Requires AutoHotkey v2.0
count := 0

^!c:: {
    global count
    count++
    ToolTip("Pressed " count " times")
    SetTimer(() => ToolTip(), -1000)
}

; Remap: Caps Lock acts as Escape.
CapsLock::Esc

; Created while the script runs. The callback receives the hotkey's name.
Hotkey("^!r", (name) => Reload())
```

- Modifiers: `^` Ctrl, `!` Alt, `+` Shift, `#` Win. `~` lets the key through, `*` ignores extra modifiers, and `$` stops the hotkey from triggering itself.
- `#HotIf expression` applies to the hotkeys below it, up to the next `#HotIf`. The expression runs at each key press, so keep it fast.
- While a hotkey's thread runs, pressing the same hotkey again does nothing, but a different one interrupts it.
- Hotkeys in an included file work, but a library should leave them to the main script.

## Sending input

| Need | Use |
| --- | --- |
| Literal text | `SendText("50% off!")`, because `Send` treats `^ ! + # { }` as commands |
| Keys | `Send("^c")`, `Send("{Enter}")`, `Send("{Down 3}")` |
| Long text | Put it on the clipboard and send `^v` |
| One control, without activating its window | `ControlSetText`, `ControlClick`, `ControlSend` |

Quote the braces: `Send({Enter})` is a broken object literal and does not load.

Copy the selection, with a time limit and the old clipboard put back:

```ahk
CopySelection() {
    saved := ClipboardAll()
    A_Clipboard := ""
    try {
        Send("^c")
        if !ClipWait(1)
            throw TimeoutError("Nothing was copied", -1)
        return A_Clipboard
    } finally {
        A_Clipboard := saved
    }
}
```

## Windows and controls

Identify a window by program or class rather than by title: `"ahk_exe notepad.exe"`, `"ahk_class CabinetWClass"`, `"ahk_id " hwnd`. Combine them in one string. Window Spy, which comes with AutoHotkey, shows the values.

`WinActivate`, `WinMove` and similar functions throw `TargetError` when nothing matches. `WinExist` and `WinActive` return 0.

```ahk
FocusOrRun(criteria, command) {
    if WinExist(criteria) {
        WinActivate()
    } else {
        Run(command)
        if !WinWait(criteria, , 10)
            throw TimeoutError("The window did not appear", -1, criteria)
        WinActivate()
    }
    if !WinWaitActive(, , 2)
        throw TimeoutError("The window did not become active", -1, criteria)
}

#n:: FocusOrRun("ahk_exe notepad.exe", "notepad.exe")
```

Mouse functions use coordinates inside the active window by default. For screen coordinates, call `CoordMode("Mouse", "Screen")`.

If a program does not expose its controls to these functions, which is common in browsers and Electron, use UI Automation from the `ahk-native` skill.

## Waiting and timers

- Prefer `WinWait`, `ClipWait`, `ProcessWait` and `KeyWait` with a timeout over a fixed `Sleep`. They return 0 when time runs out.
- `SetTimer(fn, 500)` repeats. `SetTimer(fn, -500)` runs once. Inside the callback, `SetTimer(, 0)` stops the timer that called it.
- A timer interrupts other code between lines. Around changes to shared state, call `Critical("On")`.
- `while !done {}` without `Sleep` uses a whole core.

## Running programs

- `Run` returns at once. `RunWait` blocks and returns the exit code.
- Put quotes around paths with spaces: `Run('"C:\My App\app.exe" --flag')`.
- To capture output, redirect to a file with `RunWait(A_ComSpec ' /c command > "file"', , "Hide")` and read it. `WScript.Shell`'s `Exec` also works but flashes a console window.
- Build paths from `A_ScriptDir`, `A_AppData` and `A_Temp`, not from a user's folder name.

## Elevation

Windows drops input that a normal script sends to an elevated window, and the script's hotkeys do nothing while such a window is active. If the user needs that, restart the script as administrator:

```ahk
if !A_IsAdmin {
    try {
        Run('*RunAs "' A_AhkPath '" /restart "' A_ScriptFullPath '"')
        ExitApp()
    } catch OSError {
        MsgBox("Without administrator rights, hotkeys do not work in elevated windows.")
    }
}
```
