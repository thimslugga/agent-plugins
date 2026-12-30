# Dark mode

AutoHotkey v2.0 has no dark mode switch. [assets/DarkGui.ahk](../assets/DarkGui.ahk) sets what the options and Windows allow: colors, the dark title bar, dark scroll bars and menus. Copy it beside the script. Create all controls first, call it once, then show the window:

```text
#Include DarkGui.ahk

window := Gui(, "Dark")
window.AddEdit("w200")
window.AddListView("w200 r5", ["Name"])
DarkGui.Apply(window)
window.Show()
```

It has been run under Wine, which does not draw Windows themes. Check the result on Windows with `capture-window.ahk` in `screen` mode.

## Limits

| Control | Problem, and what to do |
| --- | --- |
| Checkbox, Radio, GroupBox | The theme ignores the text color. The helper removes the theme from these controls, so the box has the older flat style |
| ListView header | The text can be dark on dark. Hide the header with `-Hdr`, or draw it with a subclass; see `winapi.md` in the `ahk-native` skill |
| Tab | The strip keeps the system color. Use buttons that show and hide groups of controls instead |
| DateTime, MonthCal, StatusBar | They ignore most colors |

- The title bar needs Windows 10 build 17763 or later. The attribute is 20 from build 18985, and 19 before that.
- Dark menus use functions of `uxtheme.dll` that Microsoft does not document. They exist from build 18362. The setting applies to every menu in the script, and a Windows update can break it.
- Users can prefer the light theme. Read it before you choose:

```ahk
UsesDarkApps() {
    key := "HKCU\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
    return !RegRead(key, "AppsUseLightTheme", 1)
}

MsgBox(UsesDarkApps() ? "dark" : "light")
```
