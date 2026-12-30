---
name: autohotkey-v2
description: >-
  Write, change and review AutoHotkey v2 scripts: hotkeys, hotstrings, remaps, Send and window automation, timers, classes, Map and Array, strings and regular expressions, files, JSON. Use when the user mentions AutoHotkey or AHK, works on a .ahk file, wants a keyboard shortcut, text expander or macro script for Windows, or asks what runs on v2.0 or v2.1-alpha. For windows and dialogs also load ahk-gui, for COM, DllCall or UI Automation ahk-native, for v1 code ahk-convert, for a script that fails ahk-debug. Do NOT use for PowerShell, AutoIt or macOS automation.
license: MIT
paths:
  - "**/*.ahk"
---

# AutoHotkey v2

Write for stock AutoHotkey v2.0 unless the script or the user asks for v2.1-alpha. Most code found online is v1, and v1 syntax does not load in v2.

## Steps

1. Read the script's `#Requires` line and the files it includes. Keep its version. Done when you know which build must run it.
2. Read the references that the task needs, from the table at the end.
3. Write the code from the rules below. Look up any built-in you are not certain about in the [official documentation](https://www.autohotkey.com/docs/v2/): functions are at `https://www.autohotkey.com/docs/v2/lib/<Name>.htm`.
4. Load-check the script. In Claude Code the plugin's hook does this after each edit, and no message from it means that the script loads cleanly. Elsewhere, run `bash "${CLAUDE_PLUGIN_ROOT}/scripts/ahk-validate.sh" script.ahk`. Done when there are no errors and no warnings.
5. A load check does not find wrong method names, missing Map keys or unbound callbacks. Run the changed path, or tell the user which path is untested. Ask before you run a script that sends input, deletes files or closes windows.

## Template

```ahk
#Requires AutoHotkey v2.0
#SingleInstance Force

; Ctrl+Alt+D types today's date.
^!d:: SendText(FormatTime(, "yyyy-MM-dd"))

; Expands "btw" followed by an end character.
::btw::by the way

; These hotkeys work only while Notepad is active.
#HotIf WinActive("ahk_exe notepad.exe")
F5:: {
    stamp := FormatTime(, "HH:mm")
    SendText(stamp " ")
}
#HotIf
```

## Rules

**Syntax**

- Assign with `:=`. A line such as `x = 5` compares and throws the result away.
- Every argument is an expression, so quote text: `Run("notepad.exe")`. `"%name%"` is literal text. Write `"Hello " name`.
- The escape character is the backtick: `` `n ``, `` `t ``, `` `" ``. `"\n"` is two characters. A `;` after a space inside a string needs `` `; ``.
- Put no space between a function name and `(` inside an expression. `x := StrLen ("abc")` joins the function to the string and throws.
- `=>` takes one expression. `=> { ... }` does not load. Use a named or nested function for more statements.
- `a && Foo()` is not a statement. Write `if a` and then `Foo()`.
- Create objects with `MyClass()`. There is no `new`.
- Pass output variables with `&`: `RegExMatch(text, pattern, &m)`, `MouseGetPos(&x, &y)`. Without it the call throws.

**Variables**

- A function can read a global without a declaration. It needs `global name` to assign one, and that includes `name += 1` and `name++`. Hotkey bodies are functions.
- Names ignore case and share one namespace with functions and classes. A local called `gui`, `map`, `array`, `format` or `string` hides the built-in for the whole function. At global level, assigning to a class name such as `file`, `gui` or `menu` does not load.
- For the same reason a field cannot share a method's name. `this.count := 0` throws "Property is read-only" in a class with a `Count()` method.
- Reading an unset variable throws. Use `IsSet(x)` or `x ?? default`. On v2.0, `??` accepts only a variable on its left, not `obj.prop` or a call.

**Data**

- Use `Map()` for keys that come from data, and an object or class for a fixed set of fields. A Map read of a missing key throws: use `m.Get(key, default)` or `m.Has(key)`.
- Arrays start at 1, and `arr[-1]` is the last element. Arrays have no `Sort`, `Join`, `Map` or `Filter`, and Map has no `Keys`.

**Callbacks**

- `this.Method` alone loses its object. Pass `this.Method.Bind(this)`, or an arrow function inside the method, which keeps `this`.
- `SetTimer(fn, 0)` stops a timer only when `fn` is the same object that started it. Each `.Bind()` makes a new one, so store it.
- An object that stores its own bound method never reaches `__Delete`. Give it a `Close()` method that stops the timer and clears the field.
- Callbacks for hotkeys, GUI events and timers receive arguments you may not want. End their parameter list with `*`.

**Errors**

- Built-ins throw. `ErrorLevel` does not exist.
- `catch` with no class catches only `Error` and its subclasses, the same as `catch Error`. `catch Any` also catches thrown strings and numbers. List specific classes first, because only the first matching clause runs.
- Do not leave a `catch` empty. Handle the error, tell the user, or say in a comment why it is safe to ignore.

## Files and JSON

- `FileRead(path, "UTF-8")`: name the encoding. The default is the system ANSI code page, not UTF-8.
- v2.0 has no JSON support. [assets/cJSON.ahk](assets/cJSON.ahk) adds it: copy it beside the script, `#Include` it, then use `JSON.Load(text)` and `JSON.Dump(value)`. Objects load as Map, arrays as Array. By default `null` loads as `""` and booleans as 1 and 0, and `Dump` writes them back that way.

## References

| Read this | When the task involves |
| --- | --- |
| [objects.md](references/objects.md) | Classes, inheritance, properties, `__Get` and `__Set`, Map, Array, sorting, copying |
| [text.md](references/text.md) | Strings, `Format`, multi-line text, regular expressions, parsing |
| [automation.md](references/automation.md) | Hotkeys, Send, windows and controls, timers, waiting, running programs, elevation |
| [versions.md](references/versions.md) | v2.1-alpha syntax, `#Requires`, one script for both versions |
