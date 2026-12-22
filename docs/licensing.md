# Licensing and corresponding source

Miso Gallery is distributed under [AGPL-3.0-only](../LICENSE) going forward. Commercial and private use are permitted under its terms. Independent third-party components retain their respective licenses.

Before this migration, the root LICENSE and Python metadata declared GPL version 3 while the README declared MIT. The historical [GPL license text](../LICENSES/GPL-3.0.txt) is preserved; the pre-migration tree is https://github.com/misospace/miso-gallery/tree/c9ede9f37f8359cf4cb22d4c62b8563add2307b6. This change does not revoke earlier valid grants or purport to resolve the scope of any historical MIT grant. Third-party assets remain subject to their own applicable terms. User-supplied gallery content is not relicensed by this change.

Distributors must convey required notices and complete corresponding source under applicable licenses. Operators of modified versions supporting remote network interaction must prominently offer the actual deployed version's corresponding source to remote users at no charge under AGPL section 13. Match source to the exact deployed revision, including modifications and required build and installation scripts. No secrets or unrelated repositories need to be published.

Canonical source: https://github.com/misospace/miso-gallery.

## Bundled components

This table inventories the components that ship in the supported Docker image. Licenses are the licenses that upstream package metadata declares. The installed environment is the authoritative set for a given build: run `pip freeze` in the image or in a development venv to list it.

| Component | Location | License | Notes |
| --- | --- | --- | --- |
| Application source: Python modules and `templates/` | Repository root, `/app` in the image | AGPL-3.0-only | Root `LICENSE` file |
| Web assets: `assets/*.js`, `templates/service-worker.js` | Copied into the image | AGPL-3.0-only | Project code |
| Icons and logo: `assets/*.png` | Copied into the image | See open question 1 | The maintainer states these were rendered with ComfyUI (PR #712). The underlying model and workflow provenance is not confirmed. |
| Tab icon: `assets/favicon.ico` | Copied into the image | See open question 1 | Derived from `assets/icon-192.png` (pixel-identical downscale to 16/32/48 px), so it carries the same provenance question. |
| Historical license text: `LICENSES/GPL-3.0.txt` | `/usr/share/doc/miso-gallery/LICENSES/` in the image | GPL-3.0 text, preserved | Prior license declaration, not the current license |
| Container base image | `python:3.15-slim` | Debian and CPython under their own free licenses | The image redistributes the base layers, so the base-image notices travel with it |
| Runtime Python dependencies | Installed from `requirements.txt` | Permissive (listed below) | Top-level: Flask (BSD-3-Clause), Werkzeug (BSD-3-Clause), gunicorn (MIT), Pillow (MIT-CMU), Authlib (BSD-3-Clause), requests (Apache-2.0), redis (MIT), cryptography (Apache-2.0 OR BSD-3-Clause), pip (MIT, tooling pin) |
| Transitive Python dependencies | Installed with the runtime set | Each retains its upstream license | Includes blinker, click, itsdangerous, Jinja2, MarkupSafe, certifi (MPL-2.0), charset-normalizer, idna, urllib3, joserfc, cffi (MIT-0), pycparser |
| Development dependencies | Not shipped | Not applicable | pytest, ruff, and coverage are absent from the image and the wheel |
| User-uploaded gallery content | Operator storage | Not relicensed | Outside the project license. The operator's responsibility. |

At the time of the issue #713 review, every runtime dependency declared a permissive or file-level free license. None declared GPL, AGPL, or SSPL terms. This inventory states the declared licenses as a fact. It is not a legal compatibility opinion.

## Open questions for the maintainer

These questions need a maintainer or legal decision. This repository does not assume an answer.

1. Logo and icon provenance: which model or workflow produced `assets/miso-gallery-logo.png`, `assets/icon-192.png`, and `assets/icon-512.png`? Do the outputs embed third-party model or workflow assets that carry their own terms? The only statement on record is "rendered with ComfyUI" in PR #712. `assets/favicon.ico` (PR #780) is a pixel-identical downscale of `assets/icon-192.png`, so it inherits the same question.
2. Scope of historical grants: the pre-migration README declared MIT. Earlier valid grants remain in force, but this repository does not resolve their exact scope: which artifacts and which recipients they cover.

## Verifying a published artifact

Run `scripts/check_image_compliance.sh <image-ref> [--revision <commit-sha>]`. The script checks that an image:

- carries the `org.opencontainers.image.licenses=AGPL-3.0-only` label;
- contains `LICENSE`, `NOTICE`, and `LICENSES/GPL-3.0.txt` under `/usr/share/doc/miso-gallery/` with the expected content;
- when you pass `--revision`, was built from that commit, per the `org.opencontainers.image.revision` label.

CI runs the script in two places. The Tests workflow runs it against the locally built `miso-gallery:test` image on every push and pull request. The Release workflow runs it against the released version tag and passes the tag's commit SHA, so a published image is tied to the exact released revision, not to a mutable branch.

Corresponding source for a release is the tagged tree. Get it from the GitHub release source archive or from `git checkout <tag>` in https://github.com/misospace/miso-gallery. The release workflow builds the image from the tagged commit, so you can match an artifact to its source exactly.
