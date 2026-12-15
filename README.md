# Miso Gallery

<p align="center">
  <img src="https://img.shields.io/docker/v/ghcr.io/misospace/miso-gallery?sort=semver&label=ghcr" alt="GHCR">
  <img src="https://github.com/misospace/miso-gallery/actions/workflows/build.yaml/badge.svg" alt="Build">
  <img src="https://img.shields.io/github/v/release/misospace/miso-gallery?sort=semver" alt="Release">
  <img src="https://img.shields.io/github/license/misospace/miso-gallery" alt="License">
</p>

> A lightweight, self-hosted image gallery for AI-generated images.

## Features

- 🍲 **Simple**: Flask-based, minimal dependencies
- 📱 **Mobile-friendly**: PWA-ready responsive design
- 🔐 **Authentication**: OIDC (Authentik, Okta, Google) + local password
- 🖼️ **Thumbnails**: Auto-generated thumbnail caching
- 🗑️ **Bulk operations**: Multi-select delete
- 🔄 **Refresh**: Live refresh button
- 🐳 **Containerized**: Docker + Kubernetes deployment ready

## Quick Start

### Docker

```bash
docker run -d --name miso-gallery \
  -p 5000:5000 \
  -v /path/to/images:/data \
  ghcr.io/misospace/miso-gallery:latest
```

### Docker Compose

```yaml
services:
  miso-gallery:
    image: ghcr.io/misospace/miso-gallery:latest
    ports:
      - "5000:5000"
    volumes:
      - ./images:/data
    environment:
      - ADMIN_PASSWORD=your-password
```

## Configuration

### Environment Variables

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `DATA_FOLDER` | No | `/data` | Path to image directory |
| `UPLOAD_DIR` | No | `$DATA_FOLDER/input` | Where in-browser uploads land. It must resolve inside `DATA_FOLDER`; the gallery-root upload button saves media here (e.g. `root/input/*` when the share is mounted at `DATA_FOLDER=/root`) so ad-hoc media can be shared without write access to the image share (issue #485). |
| `MAX_UPLOAD_BYTES` | No | `2147483648` | Max bytes per upload request (2 GiB). |
| `TAG_DATABASE` | No | `$DATA_FOLDER/.miso-gallery-tags.sqlite3` | Path to the SQLite tag database. **Recommended to set this outside `DATA_FOLDER`** on NFS or snapshot-based backups — see [Backup Considerations](docs/runbook.md#backup-considerations-tag-database-placement). |
| `IMAGE_BASE_URL` | No | - | Base URL for shareable links |
| `PORT` | No | `5000` | Server port |

### Authentication

Miso Gallery supports two authentication methods:

#### Local Password (Default)

```bash
docker run -d \
  -e ADMIN_PASSWORD=your-password \
  ghcr.io/misospace/miso-gallery:latest
```

#### OIDC / Authentik

```bash
docker run -d \
  -e AUTH_TYPE=oidc \
  -e OIDC_ISSUER=https://authentik.yourdomain.com \
  -e OIDC_CLIENT_ID=miso-gallery \
  -e OIDC_CLIENT_SECRET=your-secret \
  -e OIDC_CALLBACK_URL=https://miso-gallery.yourdomain.com/auth/callback \
  -e SECRET_KEY=your-session-secret \
  ghcr.io/misospace/miso-gallery:latest
```

#### Auth Configuration Options

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `AUTH_TYPE` | No | `local` | Auth method: `local`, `oidc`, or `none`. When `oidc` is set, the OIDC env vars below must also be fully configured (`OIDC_ENABLED=true` plus `OIDC_ISSUER`, `OIDC_CLIENT_ID`, `OIDC_CLIENT_SECRET`); otherwise the app falls back to local password auth if `ADMIN_PASSWORD` is set, or to no auth (issue #449). |
| `ADMIN_PASSWORD` | If local | - | Password for local auth (plaintext or Werkzeug hash: `pbkdf2:` / `scrypt:`) |
| `SECRET_KEY` | Yes | - | Flask secret for sessions. Generate with: `python -c "import secrets; print(secrets.token_urlsafe(48))"` |
| `LLM_READ_API_KEYS` | No | - | Comma-separated Bearer tokens with **read scope** (list, view, thumbnails). Write-scoped keys are also accepted here. |
| `LLM_WRITE_API_KEYS` | No | - | Comma-separated Bearer tokens with **write scope** (delete, dedup, bulk operations, task execution). |
| `LLM_API_KEYS` | No | — | Legacy single var; functions as both read and write. Deprecated in favour of `LLM_READ_API_KEYS` / `LLM_WRITE_API_KEYS`. |
| `OIDC_ISSUER` | If OIDC | - | OIDC provider URL (e.g., https://authentik.example.com) |
| `OIDC_CLIENT_ID` | If OIDC | - | OIDC client ID |
| `OIDC_CLIENT_SECRET` | If OIDC | - | OIDC client secret |
| `OIDC_CALLBACK_URL` | If OIDC | - | Callback URL for OIDC |
| `OIDC_TOKEN_URL` | No | - | Explicit token endpoint for OIDC token refresh. Normally not needed: the app reads `token_endpoint` from the provider's discovery document (`<OIDC_ISSUER>/.well-known/openid-configuration`). Set this only if your provider's discovery document is unreachable or you need to override the endpoint. |

Any conformant OIDC provider works (Authentik, Keycloak, Auth0, Okta, ...): the token endpoint used by `/auth/oidc/refresh` is resolved from the provider's discovery document, so non-Authentik providers need no extra configuration.

#### Rate Limiting

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `RATE_LIMIT_REDIS_URL` | No | - | Redis/Dragonfly URL for shared rate-limit state (falls back to in-memory if unset/unreachable) |
| `RATE_LIMIT_PREFIX` | No | `miso-gallery:ratelimit` | Key prefix for rate-limit entries |
| `RATE_LIMIT_ROUTE_LIMITS` | No | - | JSON overrides keyed by Flask endpoint name, e.g. `{"auth":{"max_requests":5,"window":300},"view":{"max_requests":60,"window":60}}`. Media endpoints are separate keys: `thumb`, `view`, and `images` |
| `TRUSTED_PROXIES` | No | - | Comma-separated IPv4/IPv6 addresses or CIDR ranges of the reverse proxies in front of the gallery. For a request from one of these addresses, the app resolves the client IP from `X-Forwarded-For` (first entry) or `CF-Connecting-IP` instead of the source IP. Each visitor then gets a separate rate-limit budget. Example: `TRUSTED_PROXIES=10.0.0.1,172.16.0.0/12`. Make sure that the proxy strips or overwrites `X-Forwarded-For` from other sources so clients cannot forge it (issue #722). |
| `TRUST_PROXY` | No | - | Set to `true` or `1` (case-insensitive, surrounding whitespace ignored) to trust `X-Forwarded-For` and `CF-Connecting-IP` from any source address. Do not use this legacy mode in production because any client can set these headers and get a fresh rate-limit budget for each value it sends. Prefer `TRUSTED_PROXIES` (issue #722). |
| `INMEMORY_RATE_LIMIT_MAX_KEYS` | No | `10000` | Maximum number of client keys tracked by the in-memory rate-limit fallback (dev only). New keys are denied while the cap is reached |
| `INMEMORY_RATE_LIMIT_CLEANUP_INTERVAL` | No | `60` | Seconds between sweeps that reclaim expired in-memory rate-limit histories (dev only) |

The resolved client IP keys each rate-limit budget and is logged as `remote_addr` in security audit events. Behavior details live in `_client_ip()` in `security.py`.

See [docs/rate-limit-shared-backend.md](docs/rate-limit-shared-backend.md) for recommended production rollout and migration plan.

#### Authentik Setup

1. Create an Application in Authentik
2. Create a Provider (OpenID Connect) with these settings:
   - Client ID: `miso-gallery`
   - Client Secret: Generate a secure secret
   - Signing Key: Select default
   - Redirect URIs: `https://miso-gallery.yourdomain.com/auth/callback`
3. Copy the Provider URL (issuer) to `OIDC_ISSUER`

## Kubernetes Deployment

### HelmRelease Example

```yaml
apiVersion: helm.toolkit.fluxcd.io/v2
kind: HelmRelease
metadata:
  name: miso-gallery
  namespace: apps
spec:
  chart:
    spec:
      chart: app-template
      version: 3.0
  values:
    controllers:
      miso-gallery:
        containers:
          app:
            image:
              repository: ghcr.io/misospace/miso-gallery
              tag: latest
            env:
              - name: ADMIN_PASSWORD
                valueFrom:
                  secretKeyRef:
                    name: miso-gallery-secrets
                    key: password
            persistence:
              data:
                type: nfs
                server: nfs.yourdomain.com
                path: /path/to/images
    service:
      app:
        ports:
          http:
            port: 5000
    route:
      app:
        hostnames:
          - gallery.yourdomain.com
        parentRefs:
          - name: envoy-external
```

## Features

### Thumbnails

Thumbnails are automatically generated and cached in `.thumb_cache/` directory. This improves loading performance for large galleries.

- Max size: 400x400
- Format: Optimized JPEG
- Auto-refresh: Thumbnails regenerate when source image changes

### Multi-Select

- Click checkboxes on images to select
- Use "Select All" / "Deselect All" buttons
- Bulk delete selected images

### Upload

The gallery root page shows an upload button (behind authentication) that saves selected media to `UPLOAD_DIR` (default `<DATA_FOLDER>/input`). `UPLOAD_DIR` must resolve within `DATA_FOLDER`; uploads reject unsafe symlink destinations and invalid image/video content. This lets users share ad-hoc media through the gallery without write access to the image share (issue #485).

### Direct Image Access

Even when authentication is enabled, direct URLs to images remain publicly accessible:

- `/view/folder/image.jpg` - Full resolution
- `/images/folder/image.jpg` - Full resolution (alias)
- `/thumb/folder/image.jpg` - Thumbnail

This allows sharing images while protecting the gallery UI.

Each of these routes is rate limited per client IP, at 120 requests per
60 seconds by default. Full-size downloads count against the `view` or
`images` quota, and thumbnails count against the `thumb` quota. Tune one
route without changing the others with `RATE_LIMIT_ROUTE_LIMITS`, for
example `{"view":{"max_requests":60,"window":60}}` (issue #706).

If the gallery runs behind a reverse proxy, add the proxy address to
`TRUSTED_PROXIES`. The limiter then tracks each client by the forwarded
`X-Forwarded-For` header. Without it, all clients behind one proxy or NAT
share a single budget because they present one source IP. If that shared
budget is expected, raise the quota with `RATE_LIMIT_ROUTE_LIMITS`.

## LLM API

Miso Gallery includes a JSON API intended for LLM agents and other machine-to-machine clients. The primary purpose is to let an external LLM client inspect and manage gallery state: list/search media, read metadata, tag, delete, bulk-delete, and deduplicate images.

Enable the API by configuring one or more API keys. The desired model:

- **Read keys** (`LLM_READ_API_KEYS`) grant access to list, view, and thumbnail endpoints.
- **Write keys** (`LLM_WRITE_API_KEYS`) grant access to delete, dedup, bulk operations, and task execution. A write key also works on read endpoints (write implies read).
- **Legacy keys** (`LLM_API_KEYS`) function as both read and write — supported for backward compatibility but deprecated.

Prefer separate read and write keys for new deployments; `LLM_API_KEYS` remains supported as a legacy all-purpose key. When explicit `LLM_READ_API_KEYS` or `LLM_WRITE_API_KEYS` are set, the legacy `LLM_API_KEYS` value is ignored.

```bash
docker run -d --name miso-gallery \
  -p 5000:5000 \
  -v /path/to/images:/data \
  -e SECRET_KEY=your-session-secret \
  -e ADMIN_PASSWORD=your-password \
  -e LLM_READ_API_KEYS=gallery-read-key \
  -e LLM_WRITE_API_KEYS=gallery-write-key \
  ghcr.io/misospace/miso-gallery:latest
```

Authenticate each request with a Bearer token:

```bash
curl -H "Authorization: Bearer gallery-read-key" \
  http://localhost:5000/api/llm/images
```

LLM API endpoints are token-authenticated and do not require CSRF tokens. Existing browser/session authentication continues to work for the UI.

### Read Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/api/llm/images?q=<query>` | Recursively list/search media. `q` matches filenames or relative paths. Supports `page` and `limit` (see [Pagination](#pagination-and-the-enumeration-cap)). |
| `GET` | `/api/llm/image/<relpath>` | Return metadata for a single image/video. |
| `GET` | `/api/llm/recent?limit=N` | Return recent media sorted by modification time. Default `50`, max `500`. Supports `page`. |
| `GET` | `/api/llm/folders` | Return folder listing with relative paths and parent folders. Supports `page` and `limit`. |

Example:

```bash
curl -H "Authorization: Bearer gallery-read-key" \
  "http://localhost:5000/api/llm/images?q=cat"
```

Response shape:

```json
{
  "count": 1,
  "total": 1,
  "page": 1,
  "per_page": 50,
  "has_more": false,
  "truncated": false,
  "images": [
    {
      "name": "cat.jpg",
      "rel_path": "cats/cat.jpg",
      "media_type": "image",
      "size": 12345,
      "size_human": "12.1 KB",
      "modified": "2026-04-28T12:34:56Z",
      "mtime": 1777398896.0,
      "view_url": "/view/cats/cat.jpg",
      "thumb_url": "/thumb/cats/cat.jpg"
    }
  ]
}
```

### Pagination and the Enumeration Cap

All three listing endpoints take `page` (default `1`) and `limit` (items per
page, default `50`, max `500`) query parameters. Every response reports
`total`, `page`, `per_page`, `has_more`, and `truncated`.

Page through a listing while `has_more` is `true`. Paging always terminates:
the first page that starts past the last item is terminal — it comes back
empty with `has_more=false`.

The scan stops at a fixed enumeration cap (`LLM_ENUMERATION_LIMIT`, 50,000
items). When a gallery holds more than the cap, responses carry
`truncated=true` and `total` counts only the items the scan saw, not the
whole gallery. Paging still ends at the terminal page described above, so
clients never loop on empty pages past the cap.

### Write Endpoints

| Method | Path | Body | Description |
|--------|------|------|-------------|
| `POST` | `/api/llm/tags` | `{"rel_path":"cats/cat.jpg","tag":"favorite","action":"add"}` | Add/remove tags. Caps per request (issue #669): max 50 tags per request and 200 characters per tag; over-limit `add` requests are rejected with 400. |
| `POST` | `/api/llm/delete` | `{"rel_path":"cats/cat.jpg"}` | Move one media file to trash and clear its thumbnail cache. |
| `POST` | `/api/llm/bulk-delete` | `{"rel_paths":["a.jpg","b.jpg"]}` | Move multiple media files to trash. |
| `POST` | `/api/llm/dedup` | `{}` or `{"remove":true}` | Find duplicate media by SHA-256. Defaults to dry-run; `remove:true` moves duplicates to trash. |

Delete example:

```bash
curl -X POST \
  -H "Authorization: Bearer gallery-write-key" \
  -H "Content-Type: application/json" \
  -d '{"rel_path":"cats/cat.jpg"}' \
  http://localhost:5000/api/llm/delete
```

Dedup dry-run example:

```bash
curl -X POST \
  -H "Authorization: Bearer gallery-write-key" \
  -H "Content-Type: application/json" \
  -d '{}' \
  http://localhost:5000/api/llm/dedup
```

### Optional: Server-Side Task Execution

Most LLM integrations do **not** need task execution. Use the gallery-management endpoints above unless you intentionally want Miso Gallery to expose a small set of preconfigured server-side automation commands.

Task execution is an optional advanced feature that reuses the existing webhook task infrastructure. It is disabled unless `WEBHOOK_ENABLED=true`, and only commands explicitly configured through `WEBHOOK_TASK_*` environment variables can be run. This can be useful for trusted maintenance or generation scripts that should run on the gallery host, but it is not required for normal LLM-to-gallery interaction.

```bash
docker run -d --name miso-gallery \
  -p 5000:5000 \
  -v /path/to/images:/data \
  -e SECRET_KEY=your-session-secret \
  -e LLM_READ_API_KEYS=gallery-read-key \
  -e LLM_WRITE_API_KEYS=gallery-write-key \
  -e WEBHOOK_ENABLED=true \
  -e 'WEBHOOK_TASK_GENERATE=python3 /data/scripts/generate.py {params.prompt}' \
  ghcr.io/misospace/miso-gallery:latest
```

Run a configured task:

```bash
curl -X POST \
  -H "Authorization: Bearer gallery-write-key" \
  -H "Content-Type: application/json" \
  -d '{"task":"generate","params":{"prompt":"a cozy bowl of miso soup"}}' \
  http://localhost:5000/api/llm/task/run
```

Task execution requires a write-scoped LLM API key. Read-scoped keys can browse gallery metadata but cannot run configured server-side tasks. Task commands run from `DATA_FOLDER`, scalar params are shell-quoted, and the timeout is controlled by `WEBHOOK_TASK_TIMEOUT` with a default of 30 seconds.

## Development

### Local Development

With [mise](https://mise.jdx.dev) installed, a single command prepares the full development
environment (pinned Python, isolated venv, dev dependencies) — see [CONTRIBUTING.md](CONTRIBUTING.md):

```bash
mise run bootstrap
```

Without mise, set up manually:

```bash
# Clone and setup
git clone https://github.com/misospace/miso-gallery.git
cd miso-gallery

# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Run development server
python app.py
```

### Building

```bash
# Build Docker image
docker build -t miso-gallery:latest .

# Run locally
docker run -p 5000:5000 -v ./images:/data miso-gallery:latest
```

### Releases

Releases are cut by the standing **release-please** PR: merge the open `release: X.Y.Z` PR, and release-please bumps `app.py`, `pyproject.toml`, and the manifest together, tags the merge commit with a plain-semver tag, and creates the GitHub release.

The **Release** workflow (triggered by a published release) validates that `APP_VERSION` in `app.py` matches the release tag before building Docker images. If they diverge, the build fails to prevent releasing a binary with an incorrect version string.

## License

[AGPL-3.0-only](LICENSE). Historical license declarations and existing grants are described in [licensing and corresponding source](docs/licensing.md).
