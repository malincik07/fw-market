#!/bin/sh
set -eu
cd "$(dirname "$0")"

# uv 0.14.0 release archives, checked before the first run.
case "$(uname -s)-$(uname -m)" in
    Darwin-arm64)
        target=aarch64-apple-darwin
        digest=9f29a3f22aff771cb5695eb5e3f77e359177e6d09ea0278b0aa3928ec6b63fb1 ;;
    Darwin-x86_64)
        target=x86_64-apple-darwin
        digest=07fdb9ee2c47f75a690aa112499a47795d16f4d4c6003e1fb039d129a7f75f45 ;;
    Linux-x86_64)
        target=x86_64-unknown-linux-gnu
        digest=5ef099434875a9c9178db4c6d058b829f9b0619aaf9258ee38dec848acc216b9 ;;
    Linux-aarch64|Linux-arm64)
        target=aarch64-unknown-linux-gnu
        digest=8c02faed8eca1fba99194a9ee56c4795ff78d894bb28559cc2898257d7a88fef ;;
    *)
        echo "This launcher supports Intel and Apple Silicon Macs, and x86-64 or ARM64 Linux." >&2
        exit 1 ;;
esac

unset PYTHONHOME PYTHONPATH VIRTUAL_ENV
export PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1
cache="${XDG_CACHE_HOME:-$HOME/.cache}/fw-market/$target"
export UV_PYTHON_INSTALL_DIR="$cache/python"
envdir="$cache/env-312"
python="$envdir/bin/python"
uv="$cache/uv-0.14.0"

if ! cmp -s requirements.txt "$envdir/installed.txt" || ! "$python" -V >/dev/null 2>&1; then
    echo "Setting up FW Market. The first launch needs an internet connection."
    mkdir -p "$cache"
    if [ ! -x "$uv" ]; then
        tmp=$(mktemp -d "$cache/download.XXXXXXXX")
        url="https://github.com/astral-sh/uv/releases/download/0.14.0/uv-$target.tar.gz"
        if command -v curl >/dev/null; then
            curl -fsSL --retry 3 "$url" -o "$tmp/uv.tar.gz"
        else
            wget -q "$url" -O "$tmp/uv.tar.gz"
        fi
        if command -v sha256sum >/dev/null; then
            actual=$(sha256sum "$tmp/uv.tar.gz")
        else
            actual=$(shasum -a 256 "$tmp/uv.tar.gz")
        fi
        if [ "${actual%% *}" != "$digest" ]; then
            echo "Download verification failed. Please try again." >&2
            exit 1
        fi
        tar -xzf "$tmp/uv.tar.gz" -C "$tmp" "uv-$target/uv"
        mv "$tmp/uv-$target/uv" "$uv"
        rm -f "$tmp/uv.tar.gz"
        rmdir "$tmp/uv-$target" "$tmp"
    fi
    if ! "$python" -V >/dev/null 2>&1; then
        "$uv" venv --no-config --no-project --managed-python --python 3.12.16 --allow-existing "$envdir"
    fi
    "$uv" pip install --no-config --no-cache --only-binary=:all: --python "$python" -r requirements.txt
    cp requirements.txt "$envdir/installed.txt"
fi

echo "Opening FW Market. Press Ctrl+C here to stop."
exec "$python" -m streamlit run app.py
