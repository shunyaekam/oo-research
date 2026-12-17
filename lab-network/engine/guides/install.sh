#!/bin/sh
set -eu

default_url=https://api.research.shunyaekam.com
default_source='git+https://github.com/shunyaekam/oo-research.git@feat/toorus-platform#subdirectory=lab-network'
source_spec=$default_source
url=
token=

usage() {
    printf '%s\n' 'Usage: sh install.sh [--token TOKEN] [--url BASE_URL] [--from WHEEL_OR_GIT]'
}

fail() {
    printf 'toorus install: %s\n' "$*" >&2
    exit 1
}

while [ "$#" -gt 0 ]; do
    case $1 in
        -h|--help) usage; exit 0 ;;
        --token|--url|--from)
            [ "$#" -ge 2 ] && [ -n "$2" ] || fail "$1 requires a value"
            case $1 in
                --token) token=$2 ;;
                --url) url=${2%/} ;;
                --from) source_spec=$2 ;;
            esac
            shift 2
            ;;
        *) usage >&2; fail "unknown argument $1" ;;
    esac
done

case $source_spec in
    -*) fail 'the install source must be a wheel, checkout path, or Git URL' ;;
    https://*.git|https://*.git#*|http://*.git|http://*.git#*) source_spec=git+$source_spec ;;
esac
skill_url=${url:-${TOORUS_URL:-$default_url}}
skill_url=${skill_url%/}
case $skill_url in
    https://*|http://*) ;;
    *) fail 'the Toorus URL must begin with https:// or http://' ;;
esac

export PATH="$HOME/.local/bin:${UV_TOOL_BIN_DIR:-$HOME/.local/bin}:${PIPX_BIN_DIR:-$HOME/.local/bin}:$PATH"
tool_python=
for candidate in python3.12 python3.13 python3.11 python3.14 python3; do
    if command -v "$candidate" >/dev/null 2>&1 &&
        "$candidate" -c 'import sys; sys.exit(sys.version_info < (3, 11))'
    then
        tool_python=$(command -v "$candidate")
        break
    fi
done

if command -v uv >/dev/null 2>&1; then
    uv tool install --upgrade --reinstall -- "$source_spec" >&2
elif command -v pipx >/dev/null 2>&1; then
    if [ -n "$tool_python" ]; then
        pipx install --force --python "$tool_python" -- "$source_spec" >&2
    else
        pipx install --force -- "$source_spec" >&2
    fi
elif [ -n "$tool_python" ]; then
    "$tool_python" -m pip install --user --upgrade -- "$source_spec" >&2
    user_bin=$("$tool_python" -m site --user-base)/bin
    PATH="$user_bin:$PATH"
else
    fail 'install uv, pipx, or Python 3.11 or later with pip and run this installer again'
fi

command -v toorus >/dev/null 2>&1 || fail 'add your installer’s tool bin directory to PATH'
toorus --json config show >/dev/null || fail 'use --from with a Toorus platform wheel or checkout'
if [ -n "$url" ]; then
    toorus config set-url "$url" >/dev/null
fi
if [ -n "$token" ]; then
    # A passed --url takes precedence over an inherited environment URL for this login.
    TOORUS_URL="${url:-${TOORUS_URL:-}}" toorus login --token "$token" >/dev/null
fi
unset token

detected=
for root in "$HOME/.claude" "${CODEX_HOME:-$HOME/.codex}" "$HOME/.agents" "$HOME/.cursor" "$HOME/.gemini"; do
    if [ -d "$root" ]; then
        detected=yes
        break
    fi
done

skills=0
if [ -n "$detected" ]; then
    command -v curl >/dev/null 2>&1 || fail 'curl is required to fetch the agent skill'
    skill_file=$(mktemp "${TMPDIR:-/tmp}/toorus-skill.XXXXXXXX")
    trap 'rm -f "$skill_file"' 0
    trap 'exit 1' HUP INT TERM
    if curl -fsSL --max-time 30 "$skill_url/SKILL.md" -o "$skill_file" &&
        grep -q '^name: toorus$' "$skill_file"; then
        for root in "$HOME/.claude" "${CODEX_HOME:-$HOME/.codex}" "$HOME/.agents" "$HOME/.cursor" "$HOME/.gemini"; do
            if [ -d "$root" ]; then
                mkdir -p "$root/skills/toorus"
                cp "$skill_file" "$root/skills/toorus/SKILL.md"
                skills=$((skills + 1))
            fi
        done
    else
        fail "CLI installed, but could not fetch the Toorus skill from $skill_url/SKILL.md"
    fi
fi

printf '\nToorus is ready.\n'
printf '  API and auth   toorus config show\n'
printf '  Agent skills   %s installed\n' "$skills"
printf '  Start          toorus catalog search "water level"\n'
printf '  Guide          %s/start.txt\n' "$skill_url"
