# v1 to v2 reference

The complete list is [Changes from v1.1 to v2.0](https://www.autohotkey.com/docs/v2/v2-changes.htm) in the official documentation. Look there for anything missing here.

## Contents

- Loads but behaves differently
- Statements and expressions
- Functions
- Labels, hotkeys and timers
- Windows
- Objects
- A full example

## Loads but behaves differently

- **`x = 5`** on its own line compares, and `x` stays as it was.
- **`"%name%"`** shows the percent signs.
- **Array literals and missing keys:** reading a missing key or index throws. v1 returned an empty string.
- **`and`, `or`, `&&`, `||`** return one of the values, not 1 or 0.
- **`!=`** ignores case, always. Use `!==` to respect it.
- **`FileAppend` and `FileRead`** use the ANSI code page unless you name an encoding. Pass `"UTF-8"`, or `"UTF-8-RAW"` for no byte order mark.
- **Default settings:** v2 starts with `SetTitleMatchMode 2` (contains) and `SendMode "Input"`. `SetBatchLines` and `#NoEnv` are gone, because v2 always behaves as if they were set.
- **Failures throw.** Code that ran on after a failed `FileDelete` or `WinActivate` now stops there. Wrap it in `try` only where v1 really meant to ignore the failure.
- **`SubStr(s, 0)`** meant the last character. Use `-1`. Other negative positions shift by one in the same way.
- **`MsgBox` options** return names, such as `"Yes"`, in place of `IfMsgBox`.
- **Global variables:** a function that assigns one needs `global`, and the v1 "super-global" declaration outside functions no longer helps.

## Statements and expressions

| v1 | v2 |
| --- | --- |
| `x = some text` | `x := "some text"` |
| `x = %y%` | `x := y` |
| `MsgBox, Hello %name%` | `MsgBox("Hello " name)` |
| `MsgBox % a . b` | `MsgBox(a . b)` |
| `"a ""quoted"" word"` | `'a "quoted" word'` |
| `If x = 5`, `IfEqual, x, 5` | `if x = 5` |
| `If x between 1 and 9` | `if x >= 1 && x <= 9` |
| `If x in a,b` | `if x ~= "i)^(a\|b)$"` |
| `If x is integer` | `if IsInteger(x)` |
| `IfExist, file` | `if FileExist("file")` |
| `IfInString, s, x` | `if InStr(s, "x")` |
| `Loop, 5` | `loop 5` |
| `Loop, Parse, s, ,` | `Loop Parse s, ","` |
| `Loop, Read, file` | `Loop Read "file"` |
| `Loop, Files, *.txt, R` | `Loop Files "*.txt", "R"` |
| `return, x` | `return x` |
| `%fn%(x)` with a name in `fn` | `%fn%(x)` still works; better, keep the function itself in the variable and call `fn(x)` |

## Functions

An output variable that came first becomes the return value. Other output variables need `&`.

| v1 | v2 |
| --- | --- |
| `StringReplace, out, in, a, b, All` | `out := StrReplace(in, "a", "b")` |
| `StringSplit, part, s, ,` | `part := StrSplit(s, ",")`, then `part[1]` |
| `StringLeft, out, s, 3` | `out := SubStr(s, 1, 3)` |
| `StringTrimRight, out, s, 1` | `out := SubStr(s, 1, -1)` |
| `StringUpper, out, s` | `out := StrUpper(s)` |
| `FileRead, text, a.txt` | `text := FileRead("a.txt")` |
| `FileSelectFile, f` | `f := FileSelect()` |
| `IniRead, v, a.ini, s, k, default` | `v := IniRead("a.ini", "s", "k", "default")` |
| `InputBox, v, Title, Prompt` | `v := InputBox("Prompt", "Title").Value`; `.Result` is `"OK"` or `"Cancel"` |
| `MsgBox, 4, Title, Text` | `MsgBox("Text", "Title", 4)` |
| `Run, app.exe, , , pid` | `Run("app.exe", , , &pid)` |
| `RunWait, x` and `ErrorLevel` | `code := RunWait("x")` |
| `Send, {Enter}` | `Send("{Enter}")` |
| `SendRaw, text` | `SendText("text")` |
| `WinGet, id, ID, A` | `id := WinGetID("A")` |
| `WinGetPos, x, y, w, h, A` | `WinGetPos(&x, &y, &w, &h, "A")` |
| `WinWait, title, , 5` and `ErrorLevel` | `if !WinWait("title", , 5)` |
| `Clipboard`, `ClipboardAll` | `A_Clipboard`, `ClipboardAll()` |
| `RegExMatch(s, "O)p", m)` | `RegExMatch(s, "p", &m)`; `m1` is `m[1]` |
| `VarSetCapacity(b, 16, 0)` | `b := Buffer(16, 0)` |
| `NumPut(5, b, 0, "Int")` | `NumPut("Int", 5, b, 0)` |
| `RegisterCallback("Fn")` | `CallbackCreate(Fn)` |
| `ComObjCreate("X")` | `ComObject("X")` |

## Labels, hotkeys and timers

- A label that `Gosub`, `SetTimer`, `Hotkey` or a `g` option used becomes a function. `Gosub, Name` becomes `Name()`.
- Look at the variables: a label shared all globals, and a function does not. Declare `global` for each one it assigns.
- Put a hotkey with several lines in braces and drop the final `return`.

| v1 | v2 |
| --- | --- |
| `SetTimer, Check, 500` | `SetTimer(Check, 500)` |
| `SetTimer, Check, Off` | `SetTimer(Check, 0)` |
| `#IfWinActive ahk_exe a.exe` | `#HotIf WinActive("ahk_exe a.exe")` |
| `#If`, `#IfWinActive` alone | `#HotIf` |
| `Hotkey, ^a, Label` | `Hotkey("^a", Function)`; the function receives the hotkey's name |
| `OnExit, Label` | `OnExit(Function)`; it receives the reason and the exit code |

## Windows

| v1 | v2 |
| --- | --- |
| `Gui, New, +Resize, Title` | `window := Gui("+Resize", "Title")` |
| `Gui, Add, Edit, vName w200, text` | `window.AddEdit("vName w200", "text")` |
| `Gui, Add, Button, gSave, OK` | `window.AddButton(, "OK").OnEvent("Click", Save)` |
| `Gui, Add, DropDownList, , A\|\|B` | `window.AddDropDownList("Choose1", ["A", "B"])` |
| `Gui, Submit, NoHide` | `values := window.Submit(false)`, then `values.Name` |
| `GuiControl, , Name, text` | `window["Name"].Value := "text"` |
| `GuiControlGet, x, , Name` | `x := window["Name"].Value` |
| `GuiClose:` | `window.OnEvent("Close", (*) => ExitApp())` |
| `GuiEscape:` | `window.OnEvent("Escape", Function)` |
| `Gui, Destroy` | `window.Destroy()` |

`v` options no longer create global variables. Replace each use of the variable with `values.Name` or `window["Name"].Value`.

## Objects

- `new Class()` becomes `Class()`.
- An object used as a dictionary, `obj[key]`, becomes a `Map`. A v1 object with fixed fields can stay `{a: 1}`, but read it with `obj.a`, since `obj["a"]` throws.
- `obj.HasKey(k)` becomes `m.Has(k)` for a Map and `obj.HasOwnProp(k)` for an object. `obj.MaxIndex()` and `obj.Length()` become `arr.Length`. `obj.Count()` becomes `m.Count`.
- `obj.Remove(i)` becomes `arr.RemoveAt(i)`, and `obj.Insert(x)` becomes `arr.Push(x)`.
- `__Get(name)` and `__Set(name, value)` gain a second parameter: `__Get(name, params)` and `__Set(name, params, value)`.

## A full example

v1:

```text
#NoEnv
count = 0
SetTimer, Check, 1000
return

Check:
IfWinActive, ahk_exe notepad.exe
{
    count++
    ToolTip, Notepad seen %count% times
}
return

^!m::
InputBox, name, Greeting, Your name?
if ErrorLevel
    return
MsgBox, 64, Greeting, Hello %name%
return
```

v2:

```ahk
#Requires AutoHotkey v2.0
count := 0
SetTimer(Check, 1000)

Check() {
    global count
    if WinActive("ahk_exe notepad.exe") {
        count++
        ToolTip("Notepad seen " count " times")
    }
}

^!m:: {
    answer := InputBox("Your name?", "Greeting")
    if answer.Result != "OK"
        return
    MsgBox("Hello " answer.Value, "Greeting", 64)
}
```
