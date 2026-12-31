# UI pages and shared assets

This document lists the six pages, the local styling that each page keeps,
and the places that must move together when a shared UI asset changes.
Read it before you change a template, a shared asset, or the service worker.

## Current state

No shared design system is merged on `main`. Each page in `templates/` is a
standalone file. Each page has its own `<style>` block. No page uses a shared
base template, a shared stylesheet, or a shared script. The only shared UI
value is `PWA_THEME_COLOR` in `app.py:345`. The app passes that one color to
each page render and to the web manifest.

Four issues track the shared UI work. Issue #799 vendors pinned shared assets
with integrity records. Issue #800 moves the six pages to a shared shell.
Issue #801 adds a light, dark, and system theme controller. Issue #802 keeps
the service worker, the install prompt, and the manifest in step with the
shared shell. All four stay open until a pull request merges them. Do not
write this document as if any of them landed. When one lands, update the
current state section in the same pull request.

## Page inventory

| Page | Template | Render call | Local styling that stays on the page |
|---|---|---|---|
| Gallery | `templates/index.html` | `app.py:607` | Navigation drawer, upload form, bulk selection, category filter, scan-limit warning, small-screen layout |
| Recent | `templates/recent.html` | `app.py:1174` | Video sizing, folder navigation, image date, heading and card inline styles |
| Trash | `templates/trash.html` | `app.py:1188` | Table layout, danger controls for empty and purge, number input |
| Login | `templates/login.html` | `app.py:1270` | Centered card, full-width inputs, OIDC button, error alert |
| Settings | `templates/settings.html` | `app.py:1432` | Maintenance form buttons and success state |
| About | `templates/about.html` | `app.py:1444` | Read-only key and value card only |

## Local styling exceptions

An exception is a style rule that serves one page and must not move into a
shared stylesheet. Keep each exception in the page that uses it. Move only the
shared head, header, and footer rules when a shared shell lands.

Duplicated blocks are exceptions in the opposite direction. They exist on
`main`, and the shared shell work must remove them.

- The PWA head appears in every page. It sets `theme-color`, the manifest link,
  the `icon-192` touch icon, and the Apple and mobile web-app metadata.
  `index.html:4-12` and `recent.html:4-12` carry the full block. The other
  four pages carry it on a single line. Only `index.html` and `recent.html`
  set `lang="en"` on the `<html>` element. The shared shell must set
  `lang="en"` on every page.
- The read-only card rules in `about.html:3-11` match the card rules in
  `settings.html:3-14`. Only `settings.html` adds form buttons and the success
  state. The shared shell can hold the card rules. The buttons stay in
  `settings.html`.
- The image grid, card, and metadata rules repeat in `index.html:60-99` and
  `recent.html:33-56`. The shared shell can hold the shared part. The drawer,
  upload, bulk, and filter rules in `index.html` stay on that page. The video,
  folder, and date rules in `recent.html` stay on that page.
- The inline service worker registration script appears in five pages.
  `index.html:267`, `recent.html:123`, `login.html:51`, `settings.html:35`,
  and `trash.html:56` carry it. `about.html` has no script. The shared shell
  must hold one copy, and the `auth_changed` cache purge must stay in that copy.
- `assets/image-metadata.js` loads only in `index.html:431` and
  `recent.html:170`. Do not add it to a page that has no metadata block.
- The search form in `index.html:172-176` and the heading and card in
  `recent.html:81,85` use inline `style=` attributes. The shared shell must
  replace inline styles with named rules. Do not copy inline styles into a
  shared stylesheet.

## Places that must move together

When a shared asset changes, update every place in this list in the same pull
request.

- `app.py` render calls. Each `render_template` call passes `theme_color`.
  A new shared value needs one entry at each call, and one definition near
  `PWA_THEME_COLOR` in `app.py:345`.
- `templates/service-worker.js`. Add a new static file to `CORE_ASSETS` only
  if the file must install with the service worker. Add a URL pattern to
  `STATIC_URL_PATTERNS` only if the service worker must cache the file at
  runtime. Bump `CACHE_VERSION` and `STATIC_CACHE` in the same change.
  Authenticated pages must stay out of both lists. The `cache.addAll()` call
  fails the whole install if one listed URL returns 404.
- `Dockerfile`. The image copies `templates/` and `assets/` as whole
  directories at `Dockerfile:14-15`. A new file inside either directory needs
  no `COPY` change. A new directory outside both needs a `COPY` line.
- `pyproject.toml`. The wheel ships Python modules only. Do not add
  `templates/` or `assets/` to `py-modules` and do not add `package-data`.
  The packaging rule sits in `docs/runbook.md` under Packaging invariant.
- `docs/licensing.md`. Add a row to the bundled components table when a new
  bundled component ships in the image.
- Tests in `tests/test_service_worker.py` and `tests/test_dockerfile_packaging.py`.
  Update the expected asset lists when the lists change.

## Update procedure

Use this procedure when issue #799 lands and a shared asset first appears.
Use it again for each later shared asset update.

1. Pin the upstream version. Record the version and the source commit in the
   pull request. Do not track a moving branch.
2. Download the asset to its final path in `assets/` or `templates/`.
   Do not edit the file in place after the download.
3. Record the SHA-256 hash of the file in the pull request and in the test
   that guards the asset. If the hash differs, stop and report the mismatch.
   Do not install the file.
4. Update every place in the list above. A shared asset that only appears in
   one page is a missing update.
5. Bump `CACHE_VERSION` and `STATIC_CACHE` in `templates/service-worker.js`.
   Old caches do not expire by themselves on a version change alone.
6. Run the tests in the next section. Do not merge on a hash match alone.

## Separate test procedure

Run these tests separately. A green result in one group does not prove the
other groups. The service worker test proves file serving and asset lists.
The page tests prove each page renders. The browser pass proves layout and
interaction.

1. Run the asset tests: `.venv/bin/pytest tests/test_service_worker.py tests/test_dockerfile_packaging.py tests/test_favicon.py -q`
2. Run the page tests: `.venv/bin/pytest tests/test_recent_smoke.py tests/test_metadata.py tests/test_csp_nonce.py -q`
3. Run the full suite: `mise run test`
4. Run the lint and consistency checks: `mise run check`
5. Open each page in a browser and run this list:
   - Gallery: open the drawer, upload an image, select two cards, and open the
     category filter.
   - Recent: open a video preview and a folder entry.
   - Trash: open the purge form and the restore form.
   - Login: sign in with the password form and with the OIDC button.
   - Settings: run the thumbnail integrity check.
   - About: read the version, auth mode, and OIDC rows.
6. Open the browser network log. Load `/service-worker.js` and each new
   asset. Confirm each response returns 200. A 404 in `CORE_ASSETS` stops the
   service worker install.
7. If issue #801 lands, repeat the browser pass with light, dark, and system
   theme selected. Until #801 lands, this step stays pending. Do not mark it
   done from the current build.

## Change checklist

Use this list for every UI pull request.

- Name the page or asset that changes. If a shared asset changes, list every
  page that loads it.
- Keep local styling exceptions in their page. Do not move a page rule into a
  shared file, and do not copy a shared rule into a page.
- Keep the service worker lists in step with the files that exist. Do not list
  a file that does not exist.
- Keep authenticated pages out of the service worker cache lists.
- Run the separate tests above and state the result of each group in the pull
  request.
- Update this document in the same pull request when the current state, a page
  exception, or a shared place changes.
