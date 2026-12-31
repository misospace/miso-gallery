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
2. Download the upstream release archive to a temporary directory. Do not
   download the raw file, and do not extract into `assets/` or `templates/`
   yet.
3. Verify the archive before you extract it. Compare its SHA-256 digest with
   the trusted expected digest for the pinned version. Take the expected
   digest from a source independent of the download, such as the upstream
   project's release signature or its published release metadata for the
   pinned commit. A digest fetched from the same page as the archive proves
   transit integrity only, not authenticity. If the digests differ, stop and
   report the mismatch. Do not use the archive.
4. Verify each extracted file against the upstream per-file manifest, such as
   the checksums file that the upstream release ships. A file that is missing
   from the manifest, or whose digest differs from the manifest entry, is not
   trusted. Do not use it.
5. Copy only the verified files to their final path in `assets/` or
   `templates/`. Do not edit a file in place after the copy.
6. Record the verified archive digest and each verified per-file digest in
   the pull request and in the test that guards the asset.
7. Update the version, the digests, and the assets in the same pull request.
   A version bump without the matching digests and asset files is a missing
   update.
8. Update every place in the list above. A shared asset that only appears in
   one page is a missing update.
9. Bump `CACHE_VERSION` and `STATIC_CACHE` in `templates/service-worker.js`.
   Old caches do not expire by themselves on a version change alone.
10. Run the tests in the next section. Do not merge on a digest match alone.

## Separate test procedure

Run each stage separately. A green result in one stage does not prove the
others. Stages 1 and 2 run before merge. Stages 3 to 5 run after the release
merges, and stages 4 and 5 also require a deployed instance. The automated tests prove file serving, asset
lists, and that each page renders. The browser pass proves layout and
interaction. The release, home-ops, and live stages prove the shipped and
deployed environment.

### Stage 1: automated tests

1. Run the asset tests: `.venv/bin/pytest tests/test_service_worker.py tests/test_dockerfile_packaging.py tests/test_favicon.py -q`
2. Run the page tests: `.venv/bin/pytest tests/test_recent_smoke.py tests/test_metadata.py tests/test_csp_nonce.py -q`
3. Run the full suite: `mise run test`
4. Run the lint and consistency checks: `mise run check`

### Stage 2: browser pass

1. Open each page in a browser and run this list:
   - Gallery: open the drawer, upload an image, select two cards, and open the
     category filter.
   - Recent: open a video preview and a folder entry.
   - Trash: open the purge form and the restore form.
   - Login: sign in with the password form and with the OIDC button.
   - Settings: run the thumbnail integrity check.
   - About: read the version, auth mode, and OIDC rows.
2. Open the browser network log. Load `/service-worker.js` and each new
   asset. Confirm each response returns 200. A 404 in `CORE_ASSETS` stops the
   service worker install.
3. Repeat the page list at every cell of the matrix below:
   - Pages: Gallery, Recent, Trash, Login, and Settings. About stays in the
     single-page list above because it is read-only.
   - Themes: light and dark. The system theme follows the OS setting once
     issue #801 lands. Until #801 lands, run only the default theme and mark
     the theme cells pending. Do not mark them done from the current build.
   - Widths: 390, 768, 1440, 1920, 2560, 3440, and 5120 CSS pixels.

   In every cell, check:
   - Resizing: change the width without a reload. The layout reflows with no
     horizontal scroll and no overlap.
   - Keyboard focus: press Tab through every control. Focus stays visible and
     reaches each interactive element.
   - Active navigation: where a page has a navigation, the current page is
     marked. Today only the Gallery drawer has one. The shared shell must
     mark the current page on every page once issue #800 lands. Until then,
     mark this check pending on the other pages.
   - Long labels: long category names and file names wrap or truncate without
     breaking the layout.
   - Contrast: text and controls stay readable. Until issue #801 lands, check
     contrast in the default theme only and mark the other theme pending.

### Stage 3: release verification

- Confirm the release-please pull request updated `CHANGELOG.md`,
  `.release-please-manifest.json`, `pyproject.toml`, and the
  `DEFAULT_APP_VERSION` block in `app.py` together. Do not cut a release by
  hand.
- After the release pull request merges, confirm the Release workflow
  validated `APP_VERSION` against the tag and published the multi-arch image
  to GHCR. See `docs/runbook.md` under "Publishing a New Release".

### Stage 4: home-ops verification

On the operator host:

- `GET /health` returns 200 with `"status": "healthy"` and the expected
  version.
- `GET /health/storage` returns 200.
- If `DATA_FOLDER` is on NFS, confirm the mount before you trust the health
  result. See `docs/runbook.md` under "Health Checks" and "NFS Failure
  Handling".

### Stage 5: live verification

Against the deployed environment, not a local build:

- Pull the published image tag from GHCR and confirm it matches the release
  tag.
- `GET /health` on the live URL returns 200 and reports the release version.
- Repeat the browser pass of stage 2 against the live instance.
- Confirm `/service-worker.js` and each shared asset return 200 on the live
  instance.

## Change checklist

Use this list for every UI pull request.

- Name the page or asset that changes. If a shared asset changes, list every
  page that loads it.
- Keep local styling exceptions in their page. Do not move a page rule into a
  shared file, and do not copy a shared rule into a page.
- Keep the service worker lists in step with the files that exist. Do not list
  a file that does not exist.
- Keep authenticated pages out of the service worker cache lists.
- Run the pre-merge stages (automated tests and browser pass) above and state
  the result of each in the pull request. Mark the post-release stages
  (release, home-ops, and live verification) and the browser matrix theme
  cells pending until they can run.
- Update this document in the same pull request when the current state, a page
  exception, or a shared place changes.
