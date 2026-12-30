# Review error handling

Find the places where a script fails and the user does not learn about it. Review only, unless the user asks for fixes.

## Steps

1. Agree on the scope: the named files, or the changed files. Leave out libraries by other people.
2. List every `try`, `catch`, `finally` and `OnError`. Search for `\b(try|catch|finally)\b|OnError`.
3. Read each one with the code around it and sort it with the table.
4. Look for calls with no handling at all that depend on something outside the script: files, windows, programs, the network, user input. Report one only if failure is likely and the standard error dialog would not help the user.
5. Report the findings, worst first: file and line, what goes wrong and when, and the fix. If there are none, say so.

## What to report

| Pattern | Problem |
| --- | --- |
| `try Something()` with no `catch`, or an empty `catch` | The error disappears |
| `catch` that only calls `OutputDebug` | Nobody sees it, unless a debugger is attached |
| A default value returned after a failure | The caller cannot tell "no data" from "failed" |
| A long `try` block | It also hides bugs in lines that were not expected to fail. Move the lines that depend on success to `else` |
| `catch Any`, or `catch` over a whole function | It hides spelling mistakes, because `UnsetError` and `MethodError` are caught too. Name the class, such as `OSError` or `TargetError` |
| `catch Error` before a specific class | The specific clause never runs |
| `throw "text"` | A plain `catch` does not catch it. Throw an `Error` object |
| A file, handle, clipboard or setting restored after the risky call | It stays changed when the call throws. Use `finally` |
| A wait function whose result is not checked | `WinWait` and `ClipWait` return 0 when time runs out; they do not throw |

A plain `catch` and `catch Error` do the same thing. Changing one to the other fixes nothing.

## What to leave alone

- A comment that gives a reason, such as `; the file may not exist yet`.
- Errors ignored during cleanup, in `__Delete` or on exit, where nothing useful can be done.
- `try` around a call whose failure is the normal case, if the next line checks the result.

## Example

```ahk
LoadSettings(path) {
    try {
        text := FileRead(path, "UTF-8")
    } catch OSError as err {
        if err.Number = 2 ; the file does not exist: first start
            return Map()
        throw Error("Could not read the settings", -1, path " (" err.Message ")")
    }
    settings := Map()
    Loop Parse text, "`n", "`r"
        if RegExMatch(A_LoopField, "^(\w+)=(.*)$", &m)
            settings[m[1]] := m[2]
    return settings
}

MsgBox(LoadSettings(A_ScriptDir "\settings.txt").Count)
```
