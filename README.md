# Spacepaper website

Live at https://dimazen.github.io. The HTML pages and `sitemap.xml` are generated: don't edit them by hand.

- **Text:** `tools/text/<language>.json`. Every language has the same keys.
- **Layout and styles:** `tools/templates/`.
- **Language selection:** `tools/language.js`.
- **Placeholders to replace:** `SUPPORT_EMAIL` and `DOWNLOAD_URL` in `tools/build.py`.

After a change, build, test, then commit everything, including the generated pages:

```sh
python3 tools/build.py
python3 tools/test_build.py
node --test tools/test_language.js
```

The translations were written by Claude and haven't been checked by native speakers yet.
