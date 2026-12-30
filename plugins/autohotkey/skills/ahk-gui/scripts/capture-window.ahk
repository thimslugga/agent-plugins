#Requires AutoHotkey v2.0
#SingleInstance Off
#Warn All, StdOut

; Save a PNG image of one window.
;
;   AutoHotkey64.exe capture-window.ahk WINDOW [FILE] [MODE]
;
;   WINDOW  a process ID, or any window criteria such as "Settings" or
;           "ahk_exe notepad.exe"
;   FILE    the PNG file to write (default: capture.png in the current folder)
;   MODE    print   ask the window to draw itself; works when it is covered (default)
;           screen  copy the pixels on the screen; the window must be visible, and
;                   the result shows exactly what the user sees
;
; Prints one line and exits with 0, or prints an error to stderr and exits with 1.

if A_Args.Length < 1 || A_Args.Length > 3
    Fail("usage: capture-window.ahk WINDOW [FILE] [print|screen]")
try {
    output := A_Args.Has(2) ? A_Args[2] : "capture.png"
    size := Capture(A_Args[1], output, A_Args.Has(3) ? A_Args[3] : "print")
    FileAppend("Saved " output " (" size ")`n", "*", "UTF-8")
} catch Error as err {
    Fail(err.Message (err.Extra = "" ? "" : ": " err.Extra))
}
ExitApp(0)

Fail(message) {
    FileAppend(message "`n", "**", "UTF-8")
    ExitApp(1)
}

Capture(window, output, mode) {
    if mode != "print" && mode != "screen"
        throw ValueError("Unknown mode", -1, mode)
    hwnd := IsInteger(window) ? WinExist("ahk_pid " window) : WinExist(window)
    if !hwnd
        throw TargetError("No such window", -1, window)
    if WinGetMinMax(hwnd) = -1
        throw Error("The window is minimized", -1, window)

    ; Both modes work in physical pixels.
    DllCall("SetThreadDpiAwarenessContext", "Ptr", -3, "Ptr")
    outer := GetRect((rect) => DllCall("GetWindowRect", "Ptr", hwnd, "Ptr", rect))
    ; The outer rectangle includes an invisible resize border. Ask DWM for the
    ; visible part (DWMWA_EXTENDED_FRAME_BOUNDS) and cut the image to that.
    visible := GetRect((rect) => DllCall("dwmapi\DwmGetWindowAttribute", "Ptr", hwnd, "UInt", 9, "Ptr", rect, "UInt", 16) = 0)
    if !visible
        visible := outer
    left := Max(visible.x - outer.x, 0), top := Max(visible.y - outer.y, 0)
    width := Min(visible.w, outer.w - left), height := Min(visible.h, outer.h - top)

    screenDC := DllCall("GetDC", "Ptr", 0, "Ptr")
    memoryDC := DllCall("CreateCompatibleDC", "Ptr", screenDC, "Ptr")
    bitmap := DllCall("CreateCompatibleBitmap", "Ptr", screenDC, "Int", outer.w, "Int", outer.h, "Ptr")
    previous := DllCall("SelectObject", "Ptr", memoryDC, "Ptr", bitmap, "Ptr")
    try {
        if mode = "print"
            ok := DllCall("PrintWindow", "Ptr", hwnd, "Ptr", memoryDC, "UInt", 2) ; PW_RENDERFULLCONTENT
        else
            ok := DllCall("BitBlt", "Ptr", memoryDC, "Int", 0, "Int", 0, "Int", outer.w, "Int", outer.h
                , "Ptr", screenDC, "Int", outer.x, "Int", outer.y, "UInt", 0xCC0020) ; SRCCOPY
        if !ok
            throw Error("Windows could not copy the window", -1, mode)
        DllCall("SelectObject", "Ptr", memoryDC, "Ptr", previous)
        SavePng(bitmap, left, top, width, height, output)
    } finally {
        DllCall("SelectObject", "Ptr", memoryDC, "Ptr", previous)
        DllCall("DeleteObject", "Ptr", bitmap)
        DllCall("DeleteDC", "Ptr", memoryDC)
        DllCall("ReleaseDC", "Ptr", 0, "Ptr", screenDC)
    }
    return width "x" height
}

; fill(buffer) writes a RECT and returns true. Returns 0 if it fails or is empty.
GetRect(fill) {
    rect := Buffer(16, 0)
    if !fill(rect)
        return 0
    x := NumGet(rect, 0, "Int"), y := NumGet(rect, 4, "Int")
    w := NumGet(rect, 8, "Int") - x, h := NumGet(rect, 12, "Int") - y
    return w > 0 && h > 0 ? {x: x, y: y, w: w, h: h} : 0
}

SavePng(bitmap, x, y, w, h, output) {
    static PixelFormat24bppRGB := 0x21808
    if !DllCall("LoadLibrary", "Str", "gdiplus", "Ptr")
        throw OSError()
    startup := Buffer(24, 0)
    NumPut("UInt", 1, startup)
    Check(DllCall("gdiplus\GdiplusStartup", "Ptr*", &token := 0, "Ptr", startup, "Ptr", 0))
    whole := 0, part := 0
    try {
        Check(DllCall("gdiplus\GdipCreateBitmapFromHBITMAP", "Ptr", bitmap, "Ptr", 0, "Ptr*", &whole))
        Check(DllCall("gdiplus\GdipCloneBitmapAreaI", "Int", x, "Int", y, "Int", w, "Int", h
            , "Int", PixelFormat24bppRGB, "Ptr", whole, "Ptr*", &part))
        encoder := Buffer(16)
        DllCall("ole32\CLSIDFromString", "Str", "{557CF406-1A04-11D3-9A73-0000F81EF32E}", "Ptr", encoder)
        Check(DllCall("gdiplus\GdipSaveImageToFile", "Ptr", part, "Str", output, "Ptr", encoder, "Ptr", 0))
    } finally {
        if part
            DllCall("gdiplus\GdipDisposeImage", "Ptr", part)
        if whole
            DllCall("gdiplus\GdipDisposeImage", "Ptr", whole)
        DllCall("gdiplus\GdiplusShutdown", "Ptr", token)
    }

    Check(status) {
        if status
            throw Error("Could not save the image", -2, "GDI+ status " status)
    }
}
