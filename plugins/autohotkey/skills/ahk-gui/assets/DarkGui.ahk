#Requires AutoHotkey v2.0

/**
 * Dark colors for an AutoHotkey v2 window. Create every control first, then call
 * DarkGui.Apply(window), then show the window.
 *
 * To change the colors, assign them (as "RRGGBB") before you call Apply.
 */
class DarkGui {
    static Back := "1E1E1E"
    static Field := "2A2A2A"
    static Text := "E6E6E6"

    static Apply(window) {
        window.BackColor := this.Back
        this.DarkTitleBar(window.Hwnd)
        this.DarkMenus()
        for , ctrl in window
            this.ApplyTo(ctrl)
    }

    static ApplyTo(ctrl) {
        switch ctrl.Type {
            case "Edit", "ListBox", "ListView", "TreeView":
                ctrl.Opt("Background" this.Field " c" this.Text)
                this.Theme(ctrl.Hwnd, "DarkMode_Explorer")
                if ctrl.Type = "ListView"
                    this.Theme(SendMessage(0x101F, 0, 0, ctrl), "DarkMode_ItemsView") ; LVM_GETHEADER
            case "ComboBox", "DDL":
                ctrl.Opt("Background" this.Field " c" this.Text)
                this.Theme(ctrl.Hwnd, "DarkMode_CFD")
            case "CheckBox", "Radio", "GroupBox":
                ; Themed controls ignore the text color, so remove their theme.
                this.Theme(ctrl.Hwnd, "", "")
                ctrl.Opt("Background" this.Back " c" this.Text)
            case "Text", "Link":
                ctrl.Opt("c" this.Text)
            case "Button", "Slider", "UpDown":
                this.Theme(ctrl.Hwnd, "DarkMode_Explorer")
        }
    }

    static Theme(hwnd, name, idList := unset) {
        if IsSet(idList)
            DllCall("uxtheme\SetWindowTheme", "Ptr", hwnd, "Str", name, "Str", idList)
        else
            DllCall("uxtheme\SetWindowTheme", "Ptr", hwnd, "Str", name, "Ptr", 0)
    }

    static DarkTitleBar(hwnd) {
        if VerCompare(A_OSVersion, "10.0.17763") < 0
            return
        ; DWMWA_USE_IMMERSIVE_DARK_MODE
        attribute := VerCompare(A_OSVersion, "10.0.18985") >= 0 ? 20 : 19
        DllCall("dwmapi\DwmSetWindowAttribute", "Ptr", hwnd, "UInt", attribute, "Int*", 1, "UInt", 4)
    }

    static DarkMenus() {
        if VerCompare(A_OSVersion, "10.0.18362") < 0
            return
        ; Exported by number only: 135 SetPreferredAppMode, 136 FlushMenuThemes.
        module := DllCall("GetModuleHandle", "Str", "uxtheme", "Ptr")
        setMode := DllCall("GetProcAddress", "Ptr", module, "Ptr", 135, "Ptr")
        flush := DllCall("GetProcAddress", "Ptr", module, "Ptr", 136, "Ptr")
        if !setMode || !flush
            return
        DllCall(setMode, "Int", 2) ; ForceDark
        DllCall(flush)
    }
}
