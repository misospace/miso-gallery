#!/bin/sh
# Verify that a built Miso Gallery image carries the license notices required
# for AGPL-3.0-only distribution, and optionally that it was built from the
# expected source revision (issue #713).
#
# Usage: scripts/check_image_compliance.sh <image-ref> [--revision <commit-sha>]
#
# The image must exist locally or be pullable from a registry. Checks:
#   * the org.opencontainers.image.licenses label is AGPL-3.0-only
#   * the required notices exist under /usr/share/doc/miso-gallery/ with the
#     expected content markers (LICENSE, NOTICE, LICENSES/GPL-3.0.txt)
#   * with --revision: the org.opencontainers.image.revision label matches the
#     given commit, tying the artifact to an exact released revision
set -eu

DOC_DIR=/usr/share/doc/miso-gallery

if [ "$#" -lt 1 ]; then
    echo "Usage: $0 <image-ref> [--revision <commit-sha>]" >&2
    exit 2
fi

IMAGE=$1
shift

EXPECTED_REVISION=""
while [ "$#" -gt 0 ]; do
    case $1 in
        --revision)
            if [ "$#" -lt 2 ]; then
                echo "--revision requires a commit sha" >&2
                exit 2
            fi
            EXPECTED_REVISION=$2
            shift 2
            ;;
        *)
            echo "Unknown argument: $1" >&2
            exit 2
            ;;
    esac
done

if ! command -v docker >/dev/null 2>&1; then
    echo "docker is required" >&2
    exit 1
fi

# Skip the pull when the image is already local (tests.yaml builds locally).
if ! docker image inspect "$IMAGE" >/dev/null 2>&1; then
    docker pull "$IMAGE"
fi

label_value() {
    value=$(docker image inspect -f "{{ index .Config.Labels \"$1\" }}" "$IMAGE" 2>/dev/null || true)
    if [ "$value" = "<no value>" ]; then
        value=""
    fi
    printf '%s' "$value"
}

licenses=$(label_value org.opencontainers.image.licenses)
if [ "$licenses" != "AGPL-3.0-only" ]; then
    echo "FAIL: org.opencontainers.image.licenses is '${licenses:-<unset>}', expected AGPL-3.0-only" >&2
    exit 1
fi
echo "OK: org.opencontainers.image.licenses is AGPL-3.0-only"

if [ -n "$EXPECTED_REVISION" ]; then
    revision=$(label_value org.opencontainers.image.revision)
    if [ "$revision" != "$EXPECTED_REVISION" ]; then
        echo "FAIL: org.opencontainers.image.revision is '${revision:-<unset>}', expected $EXPECTED_REVISION" >&2
        exit 1
    fi
    echo "OK: org.opencontainers.image.revision matches $EXPECTED_REVISION"
fi

if ! docker run --rm --entrypoint /bin/sh "$IMAGE" -c "
    set -eu
    test -s $DOC_DIR/LICENSE
    grep -q 'GNU AFFERO GENERAL PUBLIC LICENSE' $DOC_DIR/LICENSE
    test -s $DOC_DIR/NOTICE
    grep -q 'AGPL-3.0-only' $DOC_DIR/NOTICE
    test -s $DOC_DIR/LICENSES/GPL-3.0.txt
    grep -q 'GNU GENERAL PUBLIC LICENSE' $DOC_DIR/LICENSES/GPL-3.0.txt
"; then
    echo "FAIL: required notices missing or unexpected under $DOC_DIR in $IMAGE" >&2
    exit 1
fi
echo "OK: required notices present under $DOC_DIR"