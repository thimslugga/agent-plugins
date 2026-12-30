# v2.0 and v2.1-alpha

Stock v2.0 is what the installer from autohotkey.com sets up. v2.1-alpha is a separate download whose syntax changed between alphas. Check `A_AhkVersion` before you rely on any of it.

`#Requires AutoHotkey v2.0` accepts every v2 build, including the v2.1 alphas. Name the lowest version whose features the script uses, so that an older build stops with a clear message.

| Feature | v2.0 | v2.1-alpha | Portable form |
| --- | --- | --- | --- |
| Multi-statement function in an expression: `(a) { ... }` | no | yes | A nested named function |
| `obj.prop ?? default` | no | yes | `obj.HasProp("prop") ? obj.prop : default` |
| `Struct` and typed properties | no | yes | `Buffer` with `NumPut` and `NumGet` |
| `"Void"` return type in `DllCall` | no | yes | Leave it out and ignore the result |
| Modules: `#Import`, `#Module` | no | yes | `#Include` |
| `=> { ... }` | no | no | A nested named function |

Differences reported for the alphas, not tested for this skill:

- A function that returns nothing gives no value instead of `""`, so using its result throws. In code for both, do not read the result of such a call.
- `GuiCtrlFromHwnd()` and `FileRead()` of an empty file also give no value. On v2.0 both return `""`.

A guard at run time does not help with syntax: the whole file must load first. Put alpha-only code in its own script, or use the portable form.

```ahk
if VerCompare(A_AhkVersion, "2.1-alpha.30") >= 0
    MsgBox("v2.1-alpha.30 or later")
```

The full lists are in the [v2 changelog](https://www.autohotkey.com/docs/v2/ChangeLog.htm) and in the [v2.1 documentation](https://www.autohotkey.com/docs/alpha/).
