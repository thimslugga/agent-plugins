# DllCall and memory

## Contents

- Types
- Output values
- Structures
- Text
- Callbacks

## Types

```ahk
; The arguments come in pairs of type and value. The last type is the result's.
hwnd := DllCall("user32\FindWindowW", "Str", "Shell_TrayWnd", "Ptr", 0, "Ptr")
if !hwnd
    throw OSError()
MsgBox(hwnd)
```

| C type | Type here |
| --- | --- |
| `int`, `LONG`, `BOOL` | `Int` |
| `UINT`, `DWORD`, `COLORREF` | `UInt` |
| `WORD`, `SHORT` | `UShort`, `Short` |
| `BYTE` | `UChar` |
| `LONGLONG` | `Int64` |
| `float`, `double` | `Float`, `Double` |
| Any handle or pointer, `WPARAM`, `LPARAM`, `SIZE_T` | `Ptr` or `UPtr` |
| `LPCWSTR` | `Str` |
| `LPCSTR` | `AStr` |

- `OSError()` with no argument reads `A_LastError`. Use it straight after the call. Only functions that document `GetLastError` set it.
- Colors for Windows are `0xBBGGRR`, not `0xRRGGBB`.
- Without a DLL name, AutoHotkey searches User32, Kernel32, ComCtl32 and Gdi32. For any other DLL, give the name. For repeated calls, load it once with `#DllLoad`.

## Output values

Add `*` to the type and pass a reference to a variable that already has a value:

```ahk
DllCall("QueryPerformanceFrequency", "Int64*", &frequency := 0)
MsgBox(frequency)
```

An unset variable throws before the call.

## Structures

Use a `Buffer`, and compute offsets by the alignment rule: each field starts at a multiple of its own size, and the total is a multiple of the largest field. On 64-bit, a pointer after one 4-byte field starts at 8, not 4.

```ahk
; NMCUSTOMDRAW starts with NMHDR { HWND from; UINT_PTR id; UINT code; }, then
; DWORD stage, then HDC hdc.
;   64-bit: 0, 8, 16, padding to 24, stage at 24, padding, hdc at 32
;   32-bit: 0, 4, 8, stage at 12, hdc at 16
HdcOffset() => A_PtrSize = 8 ? 32 : 16

rect := Buffer(16, 0)
if !DllCall("GetWindowRect", "Ptr", WinExist("ahk_class Shell_TrayWnd"), "Ptr", rect)
    throw OSError()
MsgBox("Width " NumGet(rect, 8, "Int") - NumGet(rect, 0, "Int") "`nhdc at " HdcOffset())
```

- Pass the `Buffer` itself for a `Ptr` parameter.
- `NumPut("Int", 1, "Int", 2, buf, offset)` puts the type first and can write several values in a row. It adds no padding.
- `Buffer(16)` is not cleared. `Buffer(16, 0)` is.
- Many structures start with their own size. Fill it in: `NumPut("UInt", buf.Size, buf)`.

## Text

```ahk
WindowsFolder() {
    buf := Buffer(260 * 2)
    length := DllCall("GetWindowsDirectoryW", "Ptr", buf, "UInt", 260, "UInt")
    if !length
        throw OSError()
    return StrGet(buf, length)
}

ToUtf8(text) {
    buf := Buffer(StrPut(text, "UTF-8")) ; the size includes the final zero
    StrPut(text, buf, "UTF-8")
    return buf
}

MsgBox(WindowsFolder() " " ToUtf8("abc").Size)
```

Give buffer sizes in the unit the function asks for. Most `W` functions count characters, not bytes.

## Callbacks

```ahk
VisibleWindows() {
    found := []
    callback := CallbackCreate(Collect, "Fast", 2)
    try
        DllCall("EnumWindows", "Ptr", callback, "Ptr", 0)
    finally
        CallbackFree(callback)
    return found

    Collect(hwnd, *) {
        if DllCall("IsWindowVisible", "Ptr", hwnd)
            found.Push(hwnd)
        return 1 ; go on
    }
}

MsgBox(VisibleWindows().Length)
```

- State the number of parameters. The default counts only the required ones, so a function with `*` or optional parameters gets the wrong number.
- Parameters arrive as unsigned pointer-sized integers. For a signed 32-bit value, convert: `value << 32 >> 32`.
- `Fast` skips starting a new thread. Use it for short callbacks that arrive while your own call runs, not for ones that can arrive at any time.
- AutoHotkey is not thread-safe. A callback from another thread, such as a low-level audio callback, crashes it.
