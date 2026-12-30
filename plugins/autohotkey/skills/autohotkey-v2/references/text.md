# Strings and regular expressions

## Contents

- Strings
- Multi-line text
- Regular expressions

## Strings

- Single and double quotes work the same. Choose the one that the text does not contain: `'He said "hi"'`. Doubling a quote to escape it is v1 and does not load.
- Join with a space or ` . `, append with `.=`. `+` is only for numbers and throws on other text.
- `=` ignores case and `==` does not. `!=` ignores case too, and `!==` does not.
- `InStr()` returns a position from 1, or 0. It ignores case unless the third argument is true.
- `StrReplace()` and `RegExReplace()` return the new text. They do not change the variable.
- `Trim(text, chars)` treats `chars` as a set. `RTrim("a, b,,", ", ")` removes every trailing comma and space.
- Split lines with `` StrSplit(text, "`n", "`r") `` so both line endings work.

```ahk
MsgBox(Format("{:05}  {:X}  {:.2f}  {:-10}|", 42, 255, 3.14159, "left"))
```

`Loop Parse text, ","` avoids building an array, and `Loop Parse text, "CSV"` handles quoted fields:

```ahk
row := 'Ann,"Smith, Jr.",31'
Loop Parse row, "CSV"
    OutputDebug(A_Index ": " A_LoopField)
```

## Multi-line text

A continuation section keeps line breaks and removes the indentation of its first line from every line:

```ahk
letter := "
(
    Dear reader,
      this line keeps two spaces.
    Regards
)"
MsgBox(letter)
```

Options go after the opening parenthesis: `(Join` followed by a separator replaces the line breaks, and `(LTrim0` keeps all indentation.

## Regular expressions

The engine is PCRE. Options go in front and end with `)`: `"i)pattern"`, `"im)pattern"`. `"/pattern/i"` searches for slashes. Options are case-sensitive: `i m s x A D J U X S C`, and `` `n ``, `` `r `` or `` `a `` for newline handling. The inline form `(?i)` works too.

Backslashes are not special in AutoHotkey strings, so write `"\d+"` and `"C:\\Users"` exactly as PCRE needs them.

```ahk
line := "2026-12-30 ERROR disk full"
if RegExMatch(line, "^(?<date>\S+) (?<level>\w+) (.*)$", &m)
    MsgBox(m.date " / " m["level"] " / " m[3] " / groups: " m.Count)
```

- `m[n]` throws when the pattern has no group `n`. It is `""` when the group exists but took no part in the match.
- For a yes or no answer, use `text ~= "pattern"`.
- `^...$` checks a whole string. Drop the anchors to search inside longer text.

To visit every match, always move forward, or a pattern that matches nothing loops forever:

```ahk
AllMatches(text, pattern) {
    found := []
    pos := 1
    while pos := RegExMatch(text, pattern, &m, pos) {
        found.Push(m[0])
        pos += Max(m.Len, 1)
    }
    return found
}

MsgBox(AllMatches("a1 b22 c333", "\d+").Length)
```

Escape text from outside before you put it in a pattern:

```ahk
EscapeRegEx(text) => RegExReplace(text, "[\\.*?+\[\]{}|()^$]", "\$0")

key := "size (mm)"
MsgBox(RegExMatch("size (mm)=40", "^" EscapeRegEx(key) "=(\d+)$", &m) ? m[1] : "no match")
```
