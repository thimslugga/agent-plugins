# Controls and layout

## Contents

- Position options
- Resizing
- DPI
- ListView
- TreeView
- Child windows
- Menus and the status bar

## Position options

With no position, a control goes below the previous one, at the same x.

| Option | Meaning |
| --- | --- |
| `xm`, `ym` | The window margin |
| `x+8`, `y+8` | 8 units after the right or bottom edge of the previous control |
| `xp`, `yp`, `wp`, `hp` | The same position or size as the previous control; add an offset with `xp+10` |
| `Section`, then `xs`, `ys` | Mark a control, then return to its left or top edge |
| `w`, `h`, `r` | Width, height, and height in text rows |

Use these options for fixed windows. They follow the font, so nothing needs to be recomputed when text changes. Fixed `y` numbers are the usual cause of overlaps.

```ahk
form := Gui(, "Two columns")
form.AddText("w80 Section", "Host")
form.AddText("wp", "Port")
form.AddEdit("w200 ys vHost")
form.AddEdit("w80 vPort Number")
form.AddButton("xm w80 Default", "Connect")
form.Show()
```

A label sits higher than the text in the Edit beside it. Give the label `yp+3`, or give both the same height and add `0x200` to the label, which centers its text vertically.

## Resizing

The Size event gives the new client size. Move every control that depends on it, and leave when the window is minimized.

```ahk
class LogWindow {
    __New() {
        this.window := Gui("+Resize +MinSize320x200", "Log", this)
        this.log := this.window.AddEdit("ReadOnly -Wrap")
        this.clear := this.window.AddButton("w80 h28", "Clear")
        this.clear.OnEvent("Click", (*) => this.log.Value := "")
        this.window.OnEvent("Size", "Arrange")
        this.window.Show("w520 h360")
    }

    Arrange(window, state, width, height) {
        if state = -1
            return
        gap := 10
        this.log.Move(gap, gap, width - gap * 2, height - 28 - gap * 3)
        this.clear.Move(width - 80 - gap, height - 28 - gap)
        this.clear.Redraw()
    }
}

LogWindow()
```

In `Move`, leave out a value to keep it: `ctrl.Move(, , 200)`. An empty string throws.

## DPI

Window and control sizes in a `Gui` are in units of 1/96 inch, and AutoHotkey scales them. `WinGetPos`, `WinMove` and `MouseGetPos` use pixels. Do not mix them. To place a window by pixels, use `WinMove(x, y, , , window.Hwnd)`. To convert, multiply or divide by `A_ScreenDPI / 96`.

## ListView

```ahk
class FileList {
    __New() {
        this.window := Gui("+Resize", "Files", this)
        this.list := this.window.AddListView("w420 r12 Grid", ["Name", "Size"])
        this.list.OnEvent("DoubleClick", "Open")
        this.window.AddButton(, "Remove selected").OnEvent("Click", "Remove")
        this.Load(A_WinDir "\*.exe")
        this.window.Show()
    }

    Load(pattern) {
        this.list.Opt("-Redraw")
        this.list.Delete()
        loop files pattern
            this.list.Add(, A_LoopFileName, A_LoopFileSize)
        this.list.ModifyCol(1, "AutoHdr")
        this.list.ModifyCol(2, "AutoHdr Integer")
        this.list.Opt("+Redraw")
    }

    Open(list, row) {
        if row
            MsgBox(list.GetText(row, 1))
    }

    Remove(*) {
        while row := this.list.GetNext()
            this.list.Delete(row)
    }
}

FileList()
```

- Rows and columns start at 1. Row 0 is the header text.
- Deleting a row renumbers the ones below, so search from the top again, as `Remove` does.
- `GetNext(row)` finds the next selected row, `GetNext(row, "Checked")` the next checked one.
- Mark numeric columns `Integer` or `Float`, or a click on the header sorts them as text.
- A click on a header changes the row order. Keep the item's ID in a hidden column (`ModifyCol(3, 0)`) instead of relying on row numbers.

## TreeView

`Add(text, parentId, options)` returns the item's ID. Keep it in a Map if you will need the item again.

```ahk
window := Gui(, "Tree")
tree := window.AddTreeView("w260 h240")
fruit := tree.Add("Fruit", , "Expand")
tree.Add("Apple", fruit)
tree.Add("Pear", fruit)
tree.OnEvent("ItemSelect", (ctrl, id) => ToolTip(id ? ctrl.GetText(id) : ""))
window.Show()

; Visit every item in display order.
id := 0
while id := tree.GetNext(id, "Full")
    OutputDebug(tree.GetText(id))
```

## Child windows

Give the child an owner so that it stays in front and has no taskbar button. For a modal dialog, disable the owner, and enable it again before the child closes. In the other order, Windows activates a different program.

```ahk
class Main {
    __New() {
        this.window := Gui(, "Main", this)
        this.window.AddButton("w160", "Settings").OnEvent("Click", "OpenSettings")
        this.window.OnEvent("Close", (*) => ExitApp())
        this.window.Show()
    }

    OpenSettings(*) {
        child := Gui("+Owner" this.window.Hwnd, "Settings")
        close := (*) => (this.window.Opt("-Disabled"), child.Destroy())
        child.AddButton("w160 Default", "Done").OnEvent("Click", close)
        child.OnEvent("Close", close)
        child.OnEvent("Escape", close)
        this.window.Opt("+Disabled")
        child.Show()
    }
}

Main()
```

`MsgBox`, `InputBox` and `FileSelect` have no owner by default and can open behind the window. Add `"Owner" window.Hwnd` to the options of `MsgBox`, or call `window.Opt("+OwnDialogs")` first in the thread that opens the dialog.

## Menus and the status bar

```ahk
window := Gui(, "Menus")
fileMenu := Menu()
fileMenu.Add("&Open`tCtrl+O", (*) => status.SetText("Open"))
fileMenu.Add()
fileMenu.Add("E&xit", (*) => ExitApp())
bar := MenuBar()
bar.Add("&File", fileMenu)
window.MenuBar := bar
window.AddText("w300 h80", "Content")
status := window.AddStatusBar(, "Ready")
window.Show()
```

The text after `` `t `` only displays the shortcut. Create the hotkey yourself, under `#HotIf WinActive("ahk_id " window.Hwnd)`.
