---
name: python-zipapp
description: >-
  Package a Python script or package into a single runnable .pyz file with the
  standard-library zipapp module. Use when asked to bundle, ship or distribute
  a Python app as one file, run `python -m zipapp`, add a shebang to an
  archive, vendor pure-Python dependencies into an archive, or choose between
  zipapp, shiv, PEX and PyInstaller.
---

# Python zipapp

`zipapp` (stdlib, Python 3.5+) zips a directory into an executable archive.
Python runs it by importing `__main__.py` from the zip. The target machine
needs a compatible Python interpreter. zipapp does not bundle one.

## Decide first

Use zipapp when all of these hold:
- The target has Python, and the version is known.
- All dependencies are pure Python.
- The app reads no data files by `__file__` path.

Otherwise use another tool:

| Need | Use |
|---|---|
| Compiled dependencies (numpy, cryptography) in one file | shiv or PEX (they extract at run time) |
| No Python on the target | PyInstaller, Nuitka, or a bundled runtime |
| Plain script with no dependencies | Ship the `.py` file |

## Build workflow

1. Lay out the source with the package under a build directory:

   ```
   build/
     myapp/__init__.py
     myapp/cli.py          # defines main()
   ```

2. Vendor dependencies into the same directory. Use `--no-compile` and
   `--upgrade` so the build is repeatable:

   ```bash
   python -m pip install --no-compile --upgrade -r requirements.txt --target build
   ```

3. Create the archive:

   ```bash
   python -m zipapp build -m "myapp.cli:main" -p "/usr/bin/env python3" -c -o myapp.pyz
   ```

   - `-m pkg.mod:func` writes a `__main__.py` that calls `func()`. Do not
     use `-m` if `build/` already has a `__main__.py`. That raises
     `ZipAppError`.
   - `-p` writes the shebang and sets the executable bit (POSIX).
     Without `-p`, run it as `python myapp.pyz`.
   - `-c` compresses (deflate). The default is stored, with no compression.
   - `-o` is required when the source is an archive.

4. Verify:

   ```bash
   ./myapp.pyz --help
   python -m zipapp --info myapp.pyz     # prints the shebang interpreter
   ```

Change the shebang of an existing archive: 
`python -m zipapp old.pyz -p /usr/bin/python3 -o new.pyz`.

## API form

Use the API when a build script needs it:

```python
import zipapp

from pathlib import Path

zipapp.create_archive(
    Path("build"),
    target=Path("dist/myapp.pyz"),
    interpreter="/usr/bin/env python3",
    main="myapp.cli:main",
    compressed=True,
    filter=lambda p: "__pycache__" not in p.parts,  # p is relative to source
)
```

- `source` can be a directory, an archive path, or a file object.
- `main` is valid only for a directory with no `__main__.py`.
- `filter` takes a `pathlib.Path` relative to the source. Return false to skip it.
- `get_interpreter(archive)` returns the shebang interpreter, or `None`.
- Errors raise `zipapp.ZipAppError` (a `ValueError`).

## Gotchas

- **Native extensions fail.** The import system cannot load `.so`, `.pyd`
  or `.dll` files from inside a zip. Do not vendor compiled wheels.
  Dependencies with compiled parts need shiv or PEX.
- **Data files.** `open(__file__)` and `os.path.dirname(__file__)` break.
  Use `importlib.resources.files("myapp") / "data.txt"`.
- **`__pycache__` and `.pyc`.** Python does not write bytecode caches
  inside the zip, so startup recompiles each run. Do not ship stale `.pyc`
  from a different Python version. Use `--no-compile` for pip and a
  `filter` to drop `__pycache__`.
- **Reproducible builds.** Zip timestamps follow file mtimes. Set the
  mtimes (for example from `SOURCE_DATE_EPOCH`) before packing if you need
  identical bytes.
- **Python version.** The archive runs on any version that supports the
  vendored code. Pure-Python wheels still pin a minimum version. Test on the
  oldest target.
- **Windows.** The shebang is ignored. The `py` launcher reads it and
  `.pyz` runs through `py`/`python`. `.pyzw` uses `pythonw` (no console).
- **Secrets and `.git`.** `create_archive` zips everything in the
  directory. Build from a clean `build/` directory, not the repo root.
- **Debugging.** The tracebacks show paths like `myapp.pyz/myapp/cli.py`.
  Unzip with `unzip -l myapp.pyz` to check the contents. The shebang line
  before the zip data is normal, because zip readers find the central
  directory from the file end.

## References

- `python -m zipapp --help`
- https://docs.python.org/3/library/zipapp.html
- PEP 441 (the design of `.pyz`)
