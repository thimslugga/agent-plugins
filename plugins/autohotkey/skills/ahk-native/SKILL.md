---
name: ahk-native
description: >-
  Call Windows and other programs from AutoHotkey v2 at a low level: COM automation of Excel, Word, Outlook and WMI, COM events, DllCall, structures in a Buffer, callbacks, window messages, subclassing, DWM window effects, and UI Automation of browsers and Electron apps with the UIA-v2 library. Use when an AutoHotkey script needs ComObject, ComCall, DllCall, NumPut, NumGet, CallbackCreate, OnMessage, SendMessage or UIA, or crashes in one of them. Do NOT use for ordinary hotkeys and window functions - use autohotkey-v2.
license: MIT
---

# AutoHotkey v2 and native Windows code

A wrong type or a freed pointer here can crash the script with no error message, or damage data without a crash. Work from documentation, not memory.

## Choose the interface

Take the first one that fits:

1. A built-in function, such as `WinSetTransparent`, `ControlSetText`, `SysGet` or `SoundSetVolume`.
2. The program's own COM objects, for Office, WMI and the Windows shell: [com.md](references/com.md).
3. UI Automation, for a program with no COM objects: [uia.md](references/uia.md).
4. `DllCall` and window messages: [dllcall.md](references/dllcall.md) and [winapi.md](references/winapi.md).

## Steps

1. Read the reference for the interface.
2. Find the function's signature in Microsoft's documentation. Write down each parameter's type, who frees the memory, and how failure is reported. Done when none of these is a guess.
3. Write the smallest call that works, with every type stated, and check its result before you add more.
4. Wrap it in a function or class that frees what it takes, in `finally` or in `Close()`.
5. Load-check the script, then run the call. A load check does not see wrong types. If you cannot run it, say so.

## Rules

- State the return type. The default is `Int`, which cuts a 64-bit handle or pointer to 32 bits.
- Handles, pointers, `WPARAM`, `LPARAM`, `LRESULT` and `SIZE_T` are pointer-sized: use `Ptr` or `UPtr`. `BOOL` is `Int`, `DWORD` is `UInt`, and `HRESULT` with the return type `"HRESULT"` throws on failure.
- Keep a `Buffer` or callback in a variable for as long as native code can use it.
- Release what you create: `CallbackFree` for callbacks, `ObjRelease` for raw interface pointers, and the matching `Delete`, `Close` or `Release` function for handles.
