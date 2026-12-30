---
name: ahk-gui
description: >-
  Build and fix AutoHotkey v2 windows: dialogs, forms, settings panels, ListView and TreeView, tabs, menus, layout, resizing, DPI, dark mode, and checking the result from a screenshot. Use when an AutoHotkey script needs a window, or its controls overlap, do not resize, lose their events or look wrong. Load autohotkey-v2 as well for the language rules. Do NOT use for automating another program's window - use autohotkey-v2 or ahk-native - or for GUIs in other languages.
license: MIT
---

# AutoHotkey v2 GUIs

## Steps

1. List the controls, the value each one holds, and what happens on OK, Cancel, Escape and resize. Done when every control has a purpose.
2. Write the window as a class, from the template. For resizing, several columns, lists or child windows, read [controls-and-layout.md](references/controls-and-layout.md) first.
3. For dark mode, read [dark-mode.md](references/dark-mode.md).
4. Load-check the script, as in the `autohotkey-v2` skill.
5. Look at the window. Start the script, then capture it to a PNG file and read that file. If you cannot run Windows programs, tell the user that nobody has seen the layout yet.

   ```bash
   AutoHotkey64.exe "${CLAUDE_PLUGIN_ROOT}/skills/ahk-gui/scripts/capture-window.ahk" "Window title" shot.png
   ```

   The tool asks the window to draw itself. If the image is black, add `screen` as a third argument, which copies the visible pixels.

   Check for overlaps, cut-off text and uneven gaps. If the window can be resized, capture it again at its smallest size.

## Template

```ahk
#Requires AutoHotkey v2.0
#SingleInstance Force

class NameDialog {
    __New(onSave) {
        this.onSave := onSave
        ; The third argument receives the events, so handlers are named as text.
        this.window := Gui("-MinimizeBox", "Your name", this)
        this.window.MarginX := 12, this.window.MarginY := 12
        this.window.SetFont("s10", "Segoe UI")

        this.window.AddText("w260", "&Name")
        this.window.AddEdit("wp vName")
        this.window.AddCheckbox("wp vRemember", "&Remember me")
        this.window.AddButton("w80 xm+92 Default", "OK").OnEvent("Click", "Save")
        this.window.AddButton("w80 x+8", "Cancel").OnEvent("Click", "Cancel")

        this.window.OnEvent("Escape", "Cancel")
        this.window.OnEvent("Close", "Cancel")
    }

    Show() => this.window.Show()

    Save(*) {
        values := this.window.Submit(false)
        if Trim(values.Name) = "" {
            MsgBox("Enter a name.", this.window.Title, "Icon! Owner" this.window.Hwnd)
            this.window["Name"].Focus()
            return
        }
        this.window.Hide()
        this.onSave.Call(values)
    }

    Cancel(*) => this.window.Hide()
}

dialog := NameDialog((values) => MsgBox("Hello " values.Name))
dialog.Show()
```

## Rules

- Do not call the variable `gui` in a function that also calls `Gui()`. Names ignore case, so it hides the class.
- Events: pass an object as the third argument of `Gui()` and give method names as text, as above. Otherwise use `this.Method.Bind(this)`. A bare `this.Method` throws `Invalid callback function`, or, if it takes `*`, runs with the control as `this`.
- End every handler's parameter list with `*`.
- `Submit()` hides the window and returns an object with one field for each `v` name. `Submit(false)` leaves it open. Read one control with `window["Name"].Value`.
- A `Gui` has `Hide()` and `Destroy()`, but no `Close()`. Hide a window that you will show again. After `Destroy()` the object is unusable.
- Hiding the last window does not end a script that has hotkeys or timers. Call `ExitApp()` from the Close handler of a program's main window.
- Keep the `Gui` in a variable or field. A window that is not on screen is destroyed with all its controls when nothing refers to it, so `list := Gui().AddListView()` leaves a dead control.
- Create controls once, in `__New`, not on each `Show()`.
- Use `&` in labels for keyboard access, put `Default` on the main button, and handle Escape.
- An event handler that works for more than about 100 ms freezes the window. Split the work with `SetTimer`, or run a second process.
- Validate on OK. Say what is wrong and move the focus to that field.
