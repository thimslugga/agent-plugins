# Classes, Map and Array

## Contents

- Classes and cleanup
- Properties
- `__Get`, `__Set` and `__Call`
- Map
- Array
- Extending built-in types

## Classes and cleanup

```ahk
class Poller {
    static Interval := 250

    __New(onTick) {
        this.onTick := onTick
        this.timer := this.Tick.Bind(this)
        SetTimer(this.timer, Poller.Interval)
    }

    Tick() {
        this.onTick.Call(A_TickCount)
    }

    Close() {
        if !this.timer
            return
        SetTimer(this.timer, 0)
        this.timer := ""
    }
}

poll := Poller((ticks) => ToolTip(ticks))
OnExit((*) => poll.Close())
```

- Objects are reference counted. `__Delete` runs as soon as the last reference goes, so its timing is predictable, but a cycle keeps the object alive. Here `this.timer` holds `this`, so `Close()` must break the cycle.
- Call the parent with `super.__New(args*)`. Call `super.__Delete()` only when the parent class defines `__Delete`; otherwise it throws `MethodError`.
- Reach static members through the class: `Poller.Interval`.
- A class can appear below the code that uses it.

## Properties

```ahk
class Temperature {
    celsius := 0

    ; Read-only: assigning to it throws.
    Kelvin => this.celsius + 273.15

    Fahrenheit {
        get => this.celsius * 9 / 5 + 32
        set => this.celsius := (value - 32) * 5 / 9
    }

    Rounded {
        get {
            return Round(this.celsius)
        }
        set {
            if !IsNumber(value)
                throw TypeError("Expected a number", -1, value)
            this.celsius := Round(value)
        }
    }
}
```

`DefineProp` adds a property to one object. Its functions receive the object first. A getter takes one parameter, a setter two, and a method takes its own parameters after the object:

```ahk
box := {w: 2, h: 3}
box.DefineProp("Area", {get: (self) => self.w * self.h})
box.DefineProp("Scale", {call: (self, n) => (self.w *= n, self.h *= n, self)})
MsgBox(box.Scale(2).Area)
```

A function stored in a plain field also receives the object first when it is called as `obj.field()`. To avoid that, keep functions in a Map: `handlers["save"]()`.

## `__Get`, `__Set` and `__Call`

The parameters are `__Get(name, params)`, `__Set(name, params, value)` and `__Call(name, params)`. Leaving out `params` throws "Too many parameters passed to function" on first use. They run only for members that do not exist.

`__Set` also runs for class-body fields such as `data := Map()` and for `this.data := ...` in `__New`, because the field does not exist yet. A class with `__Set` must create its own storage with `DefineProp`:

```ahk
class Settings {
    __New() {
        this.DefineProp("store", {value: Map()})
    }

    __Get(name, params) {
        if !this.store.Has(name)
            throw PropertyError("Unknown setting", -1, name)
        return this.store[name]
    }

    __Set(name, params, value) {
        this.store[name] := value
    }
}
```

## Map

```ahk
ages := Map("Ann", 31, "Bo", 27)
ages["Cy"] := 45
MsgBox(ages.Get("Dee", "unknown"))
for name, age in ages
    OutputDebug(name ": " age)
```

- Iteration is in key order, numbers before strings, not in insertion order. Keep an Array of keys if order matters.
- `m[1]` and `m["1"]` are different keys. A floating-point key becomes a string.
- String keys are case-sensitive. To change that, set `m.CaseSense := false` while the Map is empty. Later it throws.
- To group items, create the bucket first:

```ahk
groups := Map()
for word in ["apple", "avocado", "banana"] {
    letter := SubStr(word, 1, 1)
    if !groups.Has(letter)
        groups[letter] := []
    groups[letter].Push(word)
}
```

An object's field names ignore case, and `for` does not work on a plain object: use `for name, value in obj.OwnProps()`.

## Array

- `for value in arr` gives values, and `for index, value in arr` gives both.
- `arr[0]` and any index past `arr.Length` throw. `arr.Get(i, default)` covers an unset element, but still throws for an index out of range.
- `arr.Delete(i)` leaves a gap. `arr.RemoveAt(i)` closes it. To remove during a loop, count down from `arr.Length`.
- `Array(10)` is `[10]`. To reserve space, set `arr.Capacity`.
- `Clone()` is shallow: nested objects are shared.

The usual helpers, since none are built in:

```ahk
Join(items, separator := ", ") {
    text := ""
    for item in items
        text .= (A_Index = 1 ? "" : separator) item
    return text
}

Filter(items, test) {
    kept := []
    for item in items
        if test(item)
            kept.Push(item)
    return kept
}

; compare(a, b) returns a negative number, 0 or a positive number. The sort is stable.
SortBy(items, compare) {
    sorted := []
    for item in items {
        at := sorted.Length + 1
        while at > 1 && compare(sorted[at - 1], item) > 0
            at--
        sorted.InsertAt(at, item)
    }
    return sorted
}

MsgBox(Join(SortBy(Filter([5, 12, 3], (n) => n < 10), (a, b) => a - b)))
```

`SortBy` is an insertion sort, good for a few thousand items. For long lists of plain text or numbers, join them with `` `n `` and use the built-in `Sort()` function.

## Extending built-in types

This changes every Array in the script, so do it only in code you own:

```ahk
Array.Prototype.DefineProp("Last", {get: (self) => self[-1]})
; Strings have no DefineProp method of their own, so borrow it from Object.
Object.Prototype.DefineProp.Call(String.Prototype, "Length", {get: StrLen})
MsgBox([1, 2, 3].Last " " "abcd".Length)
```
