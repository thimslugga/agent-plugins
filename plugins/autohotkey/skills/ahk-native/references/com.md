# COM

## Contents

- Office
- WMI
- Shell and scripting objects
- Events
- Typed values and arrays
- Interfaces without IDispatch

## Office

```ahk
ExportRows(rows, target) {
    excel := ComObject("Excel.Application")
    try {
        excel.DisplayAlerts := false
        book := excel.Workbooks.Add()
        sheet := book.Worksheets(1)
        for r, row in rows
            for c, value in row
                sheet.Cells(r, c).Value := value
        book.SaveAs(target)
        book.Close(false)
    } finally {
        excel.Quit()
    }
}

ExportRows([["Name", "Age"], ["Ann", 31]], A_Temp "\people.xlsx")
```

- `Quit()` belongs in `finally`. Otherwise a failure leaves an invisible Excel process that locks the file.
- `ComObjActive("Excel.Application")` connects to the copy that the user has open. Do not quit that one.
- Named arguments from VBA do not exist here. Use positions, and leave a gap for an argument you skip: `sheet.Copy(, lastSheet)`.
- VBA constants such as `xlUp` are not defined. Write the number and name it in a comment.
- Reading many cells one by one is slow. `sheet.Range("A1:C500").Value` returns a two-dimensional array: `data[row, column]`, from 1.
- A failed method or property throws a plain `Error`, and its message starts with the HRESULT, such as `(0x800A03EC)`. `ComCall` throws `OSError`, with the HRESULT in `err.Number`.
- Office refuses calls while a cell is being edited or a dialog is open. Try again after a pause, a limited number of times.

## WMI

```ahk
wmi := ComObjGet("winmgmts:")
for process in wmi.ExecQuery("SELECT Name, ProcessId FROM Win32_Process")
    OutputDebug(process.ProcessId " " process.Name)
```

`for` walks any COM collection.

## Shell and scripting objects

```ahk
request := ComObject("WinHttp.WinHttpRequest.5.1")
request.SetTimeouts(5000, 5000, 5000, 15000)
request.Open("GET", "https://www.autohotkey.com/download/2.0/version.txt")
request.Send()
if request.Status != 200
    throw Error("Request failed", -1, request.Status " " request.StatusText)
MsgBox(request.ResponseText)
```

`Shell.Application` covers folders, zip files and shortcuts' targets. `InternetExplorer.Application` no longer works on current Windows.

## Events

Pass an object whose method names match the event names. Each handler receives the event's arguments and then the COM object, so end the list with `*`.

```ahk
class ExcelEvents {
    SheetChange(sheet, range, *) {
        ToolTip("Changed " range.Address)
    }

    WorkbookBeforeClose(book, &cancel, *) {
        ; Declare a by-reference argument with & and assign to it to answer.
        if MsgBox("Close " book.Name "?", , "YesNo") = "No"
            cancel := true
    }
}

excel := ComObject("Excel.Application")
ComObjConnect(excel, ExcelEvents())
excel.Visible := true
excel.Workbooks.Add()
OnExit((*) => ComObjConnect(excel))
```

Events stop when the script drops its last reference to the COM object. `ComObjConnect(excel)` disconnects.

## Typed values and arrays

AutoHotkey converts numbers and text. Give a type when the method insists on one:

| Need | Write |
| --- | --- |
| True or false | `ComValue(0xB, -1)`, `ComValue(0xB, 0)` |
| Null | `ComValue(1, 0)` |
| A by-reference integer | `buf := Buffer(4, 0)`, pass `ComValue(0x4003, buf.Ptr)`, then `NumGet(buf, "Int")` |
| An array | `ComObjArray(0xC, count)`, with indexes from 0 |

```ahk
parts := ComObjArray(0xC, 2) ; VT_VARIANT
parts[0] := "a"
parts[1] := 2
for part in parts
    OutputDebug(part)
```

## Interfaces without IDispatch

`ComCall(index, object, types...)` calls a method by its position in the interface's table. Positions 0 to 2 belong to `IUnknown`. The interface's own methods follow in the order of the header file, not in the alphabetical order of the documentation. Without a return type, a failing `HRESULT` throws.

```ahk
; ITaskbarList: hide a window's taskbar button for two seconds.
list := ComObject("{56FDF344-FD6D-11d0-958A-006097C9A090}", "{56FDF342-FD6D-11d0-958A-006097C9A090}")
ComCall(3, list) ; HrInit
window := Gui(, "Taskbar")
window.Show("w200 h80")
ComCall(5, list, "Ptr", window.Hwnd) ; DeleteTab
Sleep(2000)
ComCall(4, list, "Ptr", window.Hwnd) ; AddTab
```

`ComObject` releases its pointer by itself. A pointer that you receive through `"Ptr*"` is yours: wrap it with `ComObjFromPtr` or `ComValue(13, ptr)`, or call `ObjRelease(ptr)`.
