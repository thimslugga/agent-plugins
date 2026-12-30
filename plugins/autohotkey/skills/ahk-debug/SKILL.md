---
name: ahk-debug
description: >-
  Use when an AutoHotkey v2 script does not load, hangs, crashes or throws an error such as UnsetError, MethodError or TargetError, when a hotkey, timer or Send does nothing, or when the user wants a review of how a script handles errors, including hidden or swallowed ones. Do NOT use for converting v1 code - use ahk-convert.
license: MIT
---

# Debug AutoHotkey v2

## Steps

1. **Get the facts.** You need the full error text with its `Specifically:` line and call stack, what the user did, what they expected, and the AutoHotkey version. Ask for what is missing. A summary of an error is not enough.
2. **Load-check the script**, as in the `autohotkey-v2` skill. Fix load errors first, from the top, because one missing brace causes others below it. Read the warnings: an unassigned variable is often the cause.
3. **Find the cause** with the tables below. Say which line fails and why.
4. **Reproduce it** in a short script when you can. If the short script works, the difference between the two is the cause.
5. **Fix the cause.** Do not hide the error with `try`.
6. **Check the fix** by running the failing case, or tell the user how to.

To review how a script handles errors, follow [error-review.md](references/error-review.md) instead.

## Messages

| Message | Usual cause |
| --- | --- |
| This line does not contain a recognized action | v1 syntax, or `return` and its value on two lines |
| `Missing "propertyname:" in object literal` | `=> { ... }`, or `Send({Enter})` without quotes |
| Function calls require a space or "(" | v1 syntax such as `MsgBox, text` |
| Missing `"` | A ` ;` inside a string, or a quote that needs a backtick |
| This global/local variable has not been assigned a value | A typing mistake, a missing function or include, or a function that assigns a global without `global` |
| This value of type "String" has no method named "Call" | A variable has the same name as the function |
| This value of type X has no property named Y | Wrong type: look at how the value was made. Often `obj.key` on a Map |
| Property is read-only | A field with the same name as a method, or a property without `set` |
| Invalid callback function | `this.Method` without `.Bind(this)`, or a handler that takes too few parameters |
| Too many parameters passed to function | A callback without `*`, or `__Get` and `__Set` without `params` |
| Item has no value | A missing Map key or an unset array element |
| Target window not found | The window is not open yet, is hidden, or has another title |
| Expected a String but got a Func | A space before `(` in an expression |
| Function recursion limit exceeded | `__Get` or `__Set` reads or sets a field that does not exist |

## No message

| Symptom | Look at |
| --- | --- |
| Hotkey does nothing in one program | That program runs as administrator and the script does not |
| Hotkey does nothing anywhere | The `#HotIf` above it, another script with the same key, or a hotkey thread that never ended |
| Send types the wrong thing | `^ ! + # { }` in the text: use `SendText`. Or the window was not active yet |
| Send is ignored, mostly in games | Try `SendEvent` with `SetKeyDelay(50, 50)`. Some games block it |
| Timer does not stop | A new `.Bind()` in the call that should stop it |
| Object's `__Delete` never runs | It stores its own bound method, or a timer still holds it |
| Script ends by itself | It has no hotkey, timer or window: add `Persistent()`. If it was in a `DllCall`, suspect a wrong type or a freed callback |
| Script hangs | A loop without `Sleep`, a wait without a timeout, or a dialog behind another window |
| Works once, then not | State left over from the first run, or a window hidden instead of destroyed |
| `if` and `else` act oddly | Missing braces. A `loop` takes the `else` that follows it as its own |

## See what happens

- Print to the console with `FileAppend("x=" x "`n", "*")`, and start the script with `/ErrorStdOut=UTF-8` so load errors go there as well. `#Warn All, StdOut` does the same for warnings.
- `OutputDebug` works without a console. DebugView or an editor shows the text. `MsgBox` changes timing and focus, so avoid it for hotkeys and window problems.
- `ListLines`, `ListVars` and `KeyHistory` show recent lines, variables and keys. The tray icon's Open command shows them too.
- An `Error` object has `Message`, `Extra`, `What`, `File`, `Line` and `Stack`.

A log for errors that nothing catches:

```ahk
OnError(LogError)

LogError(err, mode) {
    text := FormatTime(, "yyyy-MM-dd HH:mm:ss") " " Type(err)
    if err is Error
        text .= ": " err.Message " [" err.Extra "]`n" err.Stack
    FileAppend(text "`n", A_ScriptDir "\errors.log", "UTF-8")
    return 0 ; keep the normal error dialog
}
```

Register it before the code it should cover.
