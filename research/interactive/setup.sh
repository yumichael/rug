#!/bin/sh
# Install locked research dependencies locally or at an external path.
set -eu

project_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P)
cd "$project_dir"
unset VIRTUAL_ENV

command -v uv >/dev/null 2>&1 || {
  echo 'Error: uv is required.' >&2
  exit 1
}

repo_root=$(CDPATH= cd -- "$project_dir/../.." && pwd -P)
default_venv="$project_dir/.venv"

trim_slashes() {
  raw=$1
  while [ "$raw" != / ] && [ "${raw%/}" != "$raw" ]; do
    raw=${raw%/}
  done
  printf '%s\n' "$raw"
}

is_reserved_dir() {
  [ "$1" = / ] || [ "$1" = "$project_dir" ] || [ "$1" = "$repo_root" ]
}

is_under_default_venv() {
  case "$1" in
    "$default_venv"/*) return 0 ;;
    *) return 1 ;;
  esac
}

resolve_env_path() {
  trimmed=$(trim_slashes "$1")
  case "$trimmed" in
    /*) ;;
    *) return 1 ;;
  esac
  if [ "$trimmed" = / ]; then
    printf '/\n'
    return 0
  fi
  parent_dir=$(dirname -- "$trimmed")
  leaf=$(basename -- "$trimmed")
  case "$leaf" in
    .|..) return 1 ;;
  esac
  resolved_parent=$(CDPATH= cd -P -- "$parent_dir" 2>/dev/null && pwd -P) || return 1
  if [ "$resolved_parent" = / ]; then
    printf '/%s\n' "$leaf"
  else
    printf '%s/%s\n' "$resolved_parent" "$leaf"
  fi
}

resolve_existing_parent() {
  trimmed=$(trim_slashes "$1")
  case "$trimmed" in
    /*) ;;
    *) return 1 ;;
  esac
  if [ "$trimmed" = / ]; then
    printf '/\n'
    return 0
  fi
  parent_dir=$(dirname -- "$trimmed")
  leaf=$(basename -- "$trimmed")
  case "$leaf" in
    .|..) return 1 ;;
  esac
  suffix="/$leaf"
  probe=$parent_dir
  while [ ! -e "$probe" ] && [ ! -L "$probe" ]; do
    part=$(basename -- "$probe")
    case "$part" in
      .|..) return 1 ;;
    esac
    suffix="/$part$suffix"
    probe=$(dirname -- "$probe")
  done
  [ -d "$probe" ] || return 1
  resolved_base=$(CDPATH= cd -P -- "$probe" 2>/dev/null && pwd -P) || return 1
  if [ "$resolved_base" = / ]; then
    printf '%s\n' "$suffix"
  else
    printf '%s%s\n' "$resolved_base" "$suffix"
  fi
}

explicit_env=${UV_PROJECT_ENVIRONMENT:-}
if [ -n "$explicit_env" ]; then
  trimmed_explicit=$(trim_slashes "$explicit_env")
  if [ "$trimmed_explicit" = .venv ] || [ "$trimmed_explicit" = ./.venv ]; then
    explicit_env=
  elif resolved_check=$(resolve_env_path "$trimmed_explicit") && [ "$resolved_check" = "$default_venv" ]; then
    explicit_env=
  fi
fi

target_env=$explicit_env
if [ -z "$target_env" ] && [ -L .venv ]; then
  target_env=$(resolve_env_path "$(readlink .venv)") || target_env=
  if [ -z "$target_env" ] || [ -L "$target_env" ] || is_reserved_dir "$target_env" || is_under_default_venv "$target_env"; then
    echo 'Error: could not infer UV_PROJECT_ENVIRONMENT from the .venv link. Set UV_PROJECT_ENVIRONMENT to its existing path and rerun setup.' >&2
    exit 1
  fi
fi

if [ -n "$target_env" ]; then
  trimmed_env=$(trim_slashes "$target_env")
  case "$trimmed_env" in
    /*) ;;
    *) echo 'Error: UV_PROJECT_ENVIRONMENT must be an absolute path.' >&2; exit 1 ;;
  esac
  if is_reserved_dir "$trimmed_env" || is_under_default_venv "$trimmed_env"; then
    echo 'Error: use a dedicated external directory for UV_PROJECT_ENVIRONMENT.' >&2
    exit 1
  fi
  if [ -e .venv ] && [ ! -L .venv ]; then
    echo 'Error: .venv exists and is not a symbolic link. Move it aside before selecting an external environment.' >&2
    exit 1
  fi

  resolved_env=$(resolve_existing_parent "$trimmed_env") || {
    echo 'Error: use a dedicated external directory for UV_PROJECT_ENVIRONMENT.' >&2
    exit 1
  }
  if is_reserved_dir "$resolved_env" || [ "$resolved_env" = "$default_venv" ] || is_under_default_venv "$resolved_env"; then
    echo 'Error: use a dedicated external directory for UV_PROJECT_ENVIRONMENT.' >&2
    exit 1
  fi
  if [ -L "$resolved_env" ]; then
    echo 'Error: external virtual environment is a symbolic link. Review that link before changing it.' >&2
    exit 1
  fi
  if [ -e "$resolved_env" ] && [ ! -d "$resolved_env" ]; then
    echo 'Error: UV_PROJECT_ENVIRONMENT must be a directory path.' >&2
    exit 1
  fi
  if [ -n "$explicit_env" ] && [ -L .venv ]; then
    existing_target=$(trim_slashes "$(readlink .venv)")
    existing_env=$(resolve_existing_parent "$existing_target") || existing_env=
    if [ "$existing_target" != "$resolved_env" ] && [ "$existing_env" != "$resolved_env" ]; then
      echo 'Error: .venv points to a different virtual environment. Review and remove that link before changing it.' >&2
      exit 1
    fi
  fi

  mkdir -p "$(dirname -- "$resolved_env")"
  export UV_PROJECT_ENVIRONMENT="$resolved_env"
  uv sync --locked
  if [ ! -L .venv ]; then
    ln -s "$resolved_env" .venv
  fi
else
  unset UV_PROJECT_ENVIRONMENT
  uv sync --locked
fi

uv run --no-sync python -m ipykernel install --user --name rug-research --display-name 'Rug research'
