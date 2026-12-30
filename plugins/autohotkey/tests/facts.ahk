#Requires AutoHotkey v2.0
#SingleInstance Off
#Warn All, Off
#Include ..\skills\autohotkey-v2\assets\cJSON.ahk

; Runs the statements that the skills make about AutoHotkey, so that a new release
; that changes one of them is noticed. Prints one line for each failure and a
; total. The exit status is the number of failures.
;
;   AutoHotkey64.exe /ErrorStdOut=UTF-8 facts.ahk

; Without this, an error outside a check opens a dialog and the run never ends.
OnError(Abort)
Abort(err, mode) {
    FileAppend("ABORT line " err.Line ": " err.Message " " err.Extra "`n", "*", "UTF-8")
    ExitApp(255)
}

checked := 0, failed := 0
counter := 0
readable := 42

Same(name, fn, expected) {
    global checked, failed
    checked++
    try
        actual := fn()
    catch Any as thrown
        actual := "threw " Type(thrown) (thrown is Error ? ": " thrown.Message : "")
    if actual == expected
        return
    failed++
    FileAppend("FAIL " name ": expected '" expected "', got '" String(actual) "'`n", "*", "UTF-8")
}

Throws(name, fn, class, text := "") {
    global checked, failed
    checked++
    try {
        fn()
        actual := "nothing"
    } catch Any as thrown {
        if thrown is class && (text = "" || InStr(thrown.Message, text))
            return
        actual := Type(thrown) (thrown is Error ? ": " thrown.Message : "")
    }
    failed++
    FileAppend("FAIL " name ": expected " class.Prototype.__Class " '" text "', got " actual "`n", "*", "UTF-8")
}

; Variables and calls
AddUndeclared() {
    counter += 1
}
FieldNamedAsMethod() {
    return Clash()
}
class Clash {
    Count() => 1
    __New() {
        this.count := 0
    }
}
ShadowedArray() {
    array := [1]
    return Array(2)
}
Same("a global is readable without a declaration", () => ReadGlobal(), 42)
ReadGlobal() => readable
Throws("assigning needs a declaration", AddUndeclared, UnsetError, "global declaration")
Throws("field named as a method", FieldNamedAsMethod, Error, "read-only")
Throws("a local hides a built-in class", ShadowedArray, MethodError, "Call")
Throws("space before the parenthesis", () => StrLen ("abc"), TypeError, "got a Func")
Throws("RegExMatch without &", () => RegExMatch("a", "a", ""), TypeError, "variable reference")
Same("backslash n is two characters", () => StrLen("\n"), 2)
Same("percent signs in text", () => "%A_Index%", "%" "A_Index%")
Same("or returns a value", () => ("" or "x"), "x")

; Errors
CatchPlain(value) {
    try {
        try
            throw value
        catch
            return "caught"
    } catch Any
        return "escaped"
}
CatchOrder() {
    try
        throw ValueError("x")
    catch Error
        return "Error"
    catch ValueError
        return "ValueError"
}
MissingFile() {
    try
        FileRead(A_Temp "\no such file")
    catch OSError as err
        return err.Number
}
Same("plain catch takes an Error", () => CatchPlain(TypeError("x")), "caught")
Same("plain catch lets text through", () => CatchPlain("x"), "escaped")
Same("the first matching catch wins", CatchOrder, "Error")
Same("a missing file is OSError 2", MissingFile, 2)
Same("the default encoding is the ANSI code page", () => A_FileEncoding, "CP0")

; Objects
class Plain {
}
class Child extends Plain {
    __Delete() {
        super.__Delete()
    }
}
class ShortGet {
    __Get(name) => 1
}
class Interceptor {
    static seen := ""
    field := 1
    __New() {
        this.other := 2
    }
    __Set(name, params, value) {
        Interceptor.seen .= name " "
        this.DefineProp(name, {value: value})
    }
}
class Life {
    static gone := 0
    Work() => 1
    __Delete() {
        Life.gone++
    }
}
Intercepted() {
    Interceptor()
    return Interceptor.seen
}
Freed(cycle) {
    Life.gone := 0
    item := Life()
    if cycle
        item.bound := item.Work.Bind(item)
    item := ""
    return Life.gone
}
FieldFunction() {
    holder := {run: (args*) => args.Length}
    handlers := Map("run", (args*) => args.Length)
    return holder.run() handlers["run"]()
}
Throws("super.__Delete without a parent method", () => Child.Prototype.__Delete(), MethodError)
Throws("__Get without params", () => ShortGet().x, Error, "Too many parameters")
Same("__Set sees class-body fields", Intercepted, "field other ")
Same("__Delete runs at once", () => Freed(false), 1)
Same("a stored bound method keeps the object", () => Freed(true), 0)
Same("a function in a field receives the object", FieldFunction, "10")
Throws("an object has no index", () => {a: 1}["a"], Error)
Same("field names ignore case", () => {Name: 1}.name, 1)

; Map and Array
Keys(items) {
    text := ""
    for key in items
        text .= key " "
    return text
}
LateCaseSense() {
    items := Map("a", 1)
    items.CaseSense := false
}
Gap() {
    items := [1, 2, 3]
    items.Delete(2)
    return items.Length items.Get(2, "unset")
}
Throws("missing Map key", () => Map()["x"], UnsetItemError)
Same("Map order", () => Keys(Map("b", 1, "a", 1, 10, 1, 9, 1)), "9 10 a b ")
Same("1 and '1' are different keys", () => Map(1, 1).Has("1"), 0)
Same("a floating-point key is text", () => Map(1.5, 1).Has("1.5"), 1)
Throws("CaseSense after the first key", LateCaseSense, Error, "empty")
Throws("index 0", () => [1][0], IndexError)
Throws("Get outside the range", () => [1].Get(5, "x"), IndexError)
Same("Delete leaves a gap", Gap, "3unset")
Same("negative index", () => [1, 2][-1], 2)
Same("Array(10) has one item", () => Array(10).Length, 1)
Throws("no Array.Sort", () => [1].Sort(), MethodError)
Throws("no Array.Join", () => [1].Join(","), MethodError)
Throws("no Map.Keys", () => Map().Keys(), MethodError)

; Text
Csv() {
    count := 0
    Loop Parse 'Ann,"Smith, Jr.",31', "CSV" {
        count++
        if count = 2
            second := A_LoopField
    }
    return count second
}
Section() {
    text := "
    (
        a
          b
    )"
    return StrReplace(text, "`n", "|")
}
Groups(n) {
    RegExMatch("ab", "(a)(x)?b", &m)
    return m[n]
}
Same("RTrim takes a set", () => RTrim("a, b,,", ", "), "a, b")
Same("CSV parsing", Csv, "3Smith, Jr.")
Same("continuation section indentation", Section, "a|  b")
Same("a group without a match", () => Groups(2), "")
Throws("a group that does not exist", () => Groups(3), ValueError)
Same("the U option", () => RegExReplace("aaa", "U)a+", "b", , 1), "baa")
Same("!= ignores case", () => ("A" != "a") ("A" !== "a"), "01")

; Timers and callbacks
Ticking(sameObject) {
    item := {n: 0}
    tick := (self) => self.n++
    first := tick.Bind(item)
    SetTimer(first, 10)
    SetTimer(sameObject ? first : tick.Bind(item), 0)
    Sleep(100)
    SetTimer(first, 0)
    return item.n > 0 ? "runs" : "stopped"
}
class Handler {
    Two(ctrl, info) => 1
}
RegisterUnbound() {
    window := Gui()
    window.AddButton().OnEvent("Click", Handler().Two)
}
Same("the same object stops a timer", () => Ticking(true), "stopped")
Same("a new Bind does not", () => Ticking(false), "runs")
Throws("SetTimer with a name", () => SetTimer("Same", 10), TypeError)
Throws("unbound event handler", RegisterUnbound, ValueError, "Invalid callback")

; Gui
SubmitName() {
    window := Gui()
    window.AddEdit("vName", "Ann")
    return window.Submit(false).Name
}
RemoveSelected() {
    window := Gui()
    list := window.AddListView(, ["A"])
    loop 5
        list.Add(A_Index = 3 ? "" : "Select", A_Index)
    while row := list.GetNext()
        list.Delete(row)
    return list.GetCount() list.GetText(1)
}
DeadControl() {
    list := Gui().AddListView(, ["A"])
    return list.GetCount()
}
Throws("a Gui without a reference is destroyed", DeadControl, Error, "destroyed")
Same("Submit returns the values", SubmitName, "Ann")
Same("removing selected rows", RemoveSelected, "13")
Throws("Move with empty text", () => Gui().AddEdit().Move(1, 1, ""), TypeError)
Throws("no Gui.Close", () => Gui().Close(), MethodError)

; Native code and versions
Throws("DllCall into an unset variable", () => DllCall("QueryPerformanceCounter", "Int64*", &never), UnsetError)
Throws("no Void type on v2.0", () => DllCall("Sleep", "UInt", 1, "Void"), Error)
Same("UTF-8 size with the final zero", () => StrPut("abc", "UTF-8"), 4)
Same("an alpha is newer than v2.0", () => VerCompare("2.1-alpha.30", "2.0.36"), 1)

; cJSON
Same("cJSON", () => JSON.Dump(JSON.Load('{"a":[1,"x",null,true]}')), '{"a":[1,"x","",1]}')

FileAppend(checked " checked, " failed " failed`n", "*", "UTF-8")
ExitApp(failed)
