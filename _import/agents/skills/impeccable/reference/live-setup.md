# Local preview

Run `scripts/preview` from the skill directory by absolute path, keeping the project as the working directory. It needs Linux, bubblewrap, Python Playwright and a locally installed Chromium browser. It starts a fresh browser profile inside a network namespace with only loopback. A dev server started with `--serve` shares that namespace and exits with the preview. Put server arguments last. Use an existing local executable or package script that already has its dependencies. Browser assets and data must be present locally.

```sh
scripts/preview shot dist/index.html --out .impeccable/review/current
scripts/preview shot http://127.0.0.1:4173 --serve npm run dev -- --host 127.0.0.1 --port 4173
scripts/preview live dist/index.html
scripts/preview motion dist/index.html --click '#open' --region '#panel' --out .impeccable/review/panel
```

For a screenshot run, inspect both desktop.png and mobile.png. For motion, compare normal and reduced samples and their timestamps. A late sample may miss a short transition. On other platforms, or when a local prerequisite is missing, use supplied screenshots, recordings, native simulator captures or a browser already configured for offline use. Record what you could verify. Never open a production URL or start a hosted preview.
