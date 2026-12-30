# Messages, subclassing and window effects

## Contents

- Receiving messages
- Sending messages
- Subclassing a control
- Window effects

## Receiving messages

`OnMessage` sees messages sent to the script's own windows. For events of the script's own controls, try `OnEvent`, `OnNotify` and `OnCommand` first.

```ahk
; Drag a window without a title bar by its background.
window := Gui("-Caption +Border", "Drag me")
window.AddText("w200 h80", "Drag the edge. Right-click closes.")
window.OnEvent("ContextMenu", (*) => ExitApp())
window.Show()
OnMessage(0x201, StartDrag) ; WM_LBUTTONDOWN

StartDrag(wParam, lParam, msg, hwnd) {
    if hwnd = window.Hwnd
        PostMessage(0xA1, 2, 0, hwnd) ; WM_NCLBUTTONDOWN on HTCAPTION
}
```

- Returning a number answers the message and stops normal handling. Returning nothing continues it.
- The handler interrupts other code. Keep it short, and move slow work out with `SetTimer(fn, -1)`.
- Broadcasts such as `WM_DEVICECHANGE` (0x219) go to top-level windows. The script's hidden main window receives them.

## Sending messages

`SendMessage` waits for the answer, five seconds by default, and throws `TimeoutError`. `PostMessage` does not wait. Both take the same window criteria as `WinExist`.

```ahk
; Turn the display off.
SendMessage(0x112, 0xF170, 2, , "ahk_class Progman") ; WM_SYSCOMMAND, SC_MONITORPOWER
```

Do not pass a pointer in a message to another process. The address means nothing there, except in messages that Windows copies for you, such as `WM_SETTEXT` and `WM_COPYDATA`.

## Subclassing a control

A subclass procedure sees every message of a window before the window does. Do not free the callback while it is attached, and detach it before the window is destroyed.

```ahk
class NoWheel {
    ; Stops the mouse wheel from changing a control's value.
    __New(ctrl) {
        this.hwnd := ctrl.Hwnd
        this.callback := CallbackCreate(this.Handle.Bind(this), "Fast", 6)
        if !DllCall("comctl32\SetWindowSubclass", "Ptr", this.hwnd, "Ptr", this.callback, "UPtr", 1, "UPtr", 0)
            throw Error("SetWindowSubclass failed")
    }

    Handle(hwnd, msg, wParam, lParam, id, data) {
        if msg = 0x20A ; WM_MOUSEWHEEL
            return 0
        if msg = 0x82 ; WM_NCDESTROY
            this.Close()
        return DllCall("comctl32\DefSubclassProc", "Ptr", hwnd, "UInt", msg, "UPtr", wParam, "Ptr", lParam, "Ptr")
    }

    Close() {
        if !this.callback
            return
        DllCall("comctl32\RemoveWindowSubclass", "Ptr", this.hwnd, "Ptr", this.callback, "UPtr", 1)
        ; Free it later: this method can be running inside the callback.
        SetTimer(CallbackFree.Bind(this.callback), -1000)
        this.callback := 0
    }
}

window := Gui(, "Wheel")
choice := window.AddDropDownList("w160 Choose1", ["One", "Two", "Three"])
guard := NoWheel(choice)
window.OnEvent("Close", (*) => (guard.Close(), ExitApp()))
window.Show()
```

## Window effects

`DwmSetWindowAttribute` styles the frame of one of the script's windows.

| Attribute | Number | Values | Since |
| --- | --- | --- | --- |
| Dark title bar | 20 (19 before build 18985) | 0, 1 | Windows 10 build 17763 |
| Corners | 33 | 1 square, 2 round, 3 small | Windows 11 build 22000 |
| Border, caption, text color | 34, 35, 36 | `0xBBGGRR` | Windows 11 build 22000 |
| Backdrop | 38 | 2 Mica, 3 Acrylic, 4 tabbed | Windows 11 build 22621 |

```ahk
SetFrame(hwnd, attribute, value) {
    DllCall("dwmapi\DwmSetWindowAttribute", "Ptr", hwnd, "UInt", attribute, "UInt*", value, "UInt", 4, "HRESULT")
}

window := Gui(, "Rounded")
window.AddText("w200 h60", "Windows 11 frame")
if VerCompare(A_OSVersion, "10.0.22000") >= 0 {
    SetFrame(window.Hwnd, 33, 2)
    SetFrame(window.Hwnd, 35, 0x302D2D)
}
window.Show()
```

A backdrop shows only where the client area is not painted, and AutoHotkey always paints it. Extending the frame with `DwmExtendFrameIntoClientArea` and a black background can show it, but controls then draw their text badly.
