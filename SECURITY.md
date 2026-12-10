# Security Policy

## Reporting a vulnerability

Report suspected security vulnerabilities privately through **GitHub Private
Vulnerability Reporting**, which is enabled for this repository: open the
repository's **Security** tab and choose **Report a vulnerability**.

Do not open a public issue, discussion, or pull request with exploit details,
and do not disclose details publicly until a coordinated disclosure date has
been agreed where practical.

Reports are acknowledged within **3 business days** and receive an initial
triage or status response within **7 business days**. Remediation and
disclosure are coordinated privately with the reporter. Resolution time
depends on severity and complexity, so no fixed patch deadline is promised.

## Supported versions

- The `main` branch is supported.
- The most recent published Miso Gallery release is supported; older releases
  are not guaranteed security fixes.

## Scope

Miso Gallery is a self-hosted, Flask-based image gallery for AI-generated
images. Users authenticate through OIDC (Authentik, Okta, Google) or a local
password account. The app serves images and generated thumbnails from a
mounted data directory and supports bulk delete. It ships as a Docker image
and runs on Kubernetes.

Reports that cross a security boundary are in scope, for example:

- authentication bypass or session handling flaws in the OIDC or local
  password flows;
- path traversal or arbitrary file read through image, thumbnail, or download
  paths;
- unauthorized or out-of-scope delete operations;
- code execution triggered while processing untrusted image files;
- leakage of OIDC client secrets or session keys into logs, responses, or
  published images.

## Not security vulnerabilities

These belong in normal GitHub issues instead:

- cosmetic rendering problems;
- ordinary CI failures;
- feature requests;
- ordinary bugs with no security impact.
