#!/bin/sh
set -eu

# Build the minified assets. Needs Node.js (esbuild is fetched by npx).

CDPATH='' cd "$(dirname "$0")/../assets/waypoint" || exit 1
version=$(node -p "require('../../package.json').version")

npx --yes esbuild dist/waypoint.css --minify --legal-comments=none \
  --banner:css="/*! waypoint.css v${version} | MIT License */" \
  --outfile=dist/waypoint.min.css
npx --yes esbuild dist/waypoint.js --minify --legal-comments=none \
  --banner:js="/*! waypoint.js v${version} | MIT License */" \
  --outfile=dist/waypoint.min.js

# One-request bundle: normalize.css first, then Waypoint. Both banners are kept.
npx --yes esbuild vendor/normalize/normalize.css --minify --legal-comments=inline \
  --outfile=dist/.normalize.min.css
cat dist/.normalize.min.css dist/waypoint.min.css >dist/waypoint.bundle.min.css
rm -f dist/.normalize.min.css
