# UI Automation

UI Automation reads and operates the controls that a program exposes to screen readers. That includes browsers, Electron apps and modern Windows apps, where `ControlClick` finds nothing.

It needs Descolada's [UIA-v2](https://github.com/Descolada/UIA-v2) library, which this plugin does not include: put `Lib/UIA.ahk` in the `Lib` folder beside the script. The examples below follow that library's interface but have not been run for this skill. Check names against the copy that the user has.

## Steps

1. Run `UIA.ahk` itself. It opens a viewer that shows the elements under the mouse. Note the target's `Type`, `Name` and `AutomationId`.
2. Choose a condition that will still be true next week. `AutomationId` is best, then `Type` with `Name`. `Name` changes with the user's language. A position in the tree breaks with the next update.
3. Wait for the element, act on it with a method, then check the result, such as a new window or a changed value.

```text
#Requires AutoHotkey v2.0
#Include <UIA>

WinWait("ahk_exe notepad.exe", , 10)
app := UIA.ElementFromHandle("ahk_exe notepad.exe")
save := app.WaitElement({Type: "Button", Name: "Save"}, 5000)
if !save
    throw TimeoutError("No Save button", -1)
save.Invoke()
```

## Methods

| Goal | Use |
| --- | --- |
| Press a button, link or menu item | `element.Invoke()` |
| Set text | `element.Value := "text"` |
| Checkbox | `element.Toggle()`, after reading `element.ToggleState` |
| List item, tab, radio button | `element.Select()` |
| Tree item, drop-down | `element.Expand()`, `element.Collapse()` |
| No method works | `element.Click("left")`, which moves the real mouse |
| See what is there | `element.Dump()`, `element.DumpAll()`, `element.Highlight()` |

The methods work on a covered window, and `Click("left")` does not.

## Problems

- **Browsers and Electron:** they build the element tree only when asked, so the first search can return almost nothing. Use `UIA.ElementFromChromium(criteria)` instead of `ElementFromHandle`.
- **Element not found:** quote the values in conditions, as in `{Type: "Button"}`. Then use `WaitElement`, not `FindElement`, because pages load late.
- **Slow searches:** start from the nearest stable parent, not from the window. For repeated reads, use a cache request.
- **Stale element:** a page that redraws makes old elements throw. Find the element again.
- **Elevated programs:** the script must be elevated too.
