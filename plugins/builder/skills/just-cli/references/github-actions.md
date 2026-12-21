# GitHub Actions

Use `extractions/setup-just@v4`. See `assets/ci.yml` for full example.

```yaml
steps:
  - uses: actions/checkout@v7

  - uses: extractions/setup-just@v4
    # with:
    #   just-version: '1.58.0'  # Optional pin (latest as of 2026-09)

  - run: just build
  - run: just test
```

## References

- https://github.com/extractions/setup-just
