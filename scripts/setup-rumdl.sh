#!/bin/sh
# Install pinned npm tools locally or under a dedicated external prefix.
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd -P)
cd "$root"
command -v node >/dev/null 2>&1 || { echo 'Error: Node.js is required.' >&2; exit 1; }
command -v npm >/dev/null 2>&1 || { echo 'Error: npm is required.' >&2; exit 1; }

infer_prefix() {
  target=$(readlink node_modules)
  target=${target%/}
  case "$target" in
    /*/node_modules)
      # Resolve the parent so this also works when its node_modules needs recreating.
      CDPATH= cd -P -- "${target%node_modules}" 2>/dev/null && pwd -P
      ;;
  esac
}

prefix=${RUG_NPM_PREFIX:-}
if [ -z "$prefix" ] && [ -L node_modules ]; then
  prefix=$(infer_prefix) || prefix=
  if [ -z "$prefix" ] || [ -L "$prefix/node_modules" ]; then
    echo 'Error: could not infer RUG_NPM_PREFIX from the node_modules link. Set RUG_NPM_PREFIX to its existing prefix and rerun setup.' >&2
    exit 1
  fi
fi

if [ -n "$prefix" ]; then
  case "$prefix" in
    /*) ;;
    *) echo 'Error: RUG_NPM_PREFIX must be an absolute path.' >&2; exit 1 ;;
  esac
  if [ "$prefix" = / ] || [ "$prefix" = "$root" ]; then
    echo 'Error: use a dedicated external directory for RUG_NPM_PREFIX.' >&2
    exit 1
  fi
  if [ -e node_modules ] && [ ! -L node_modules ]; then
    echo 'Error: node_modules is a directory. Move it aside before selecting an external install.' >&2
    exit 1
  fi
  mkdir -p "$prefix"
  resolved_prefix=$(CDPATH= cd -P -- "$prefix" && pwd -P)
  if [ "$resolved_prefix" = / ] || [ "$resolved_prefix" = "$root" ]; then
    echo 'Error: use a dedicated external directory for RUG_NPM_PREFIX.' >&2
    exit 1
  fi
  modules="$resolved_prefix/node_modules"
  if [ -L "$modules" ]; then
    echo 'Error: external node_modules is a symbolic link. Review that link before changing it.' >&2
    exit 1
  fi
  if [ -n "${RUG_NPM_PREFIX:-}" ] && [ -L node_modules ]; then
    existing_target=$(readlink node_modules)
    existing_prefix=$(infer_prefix) || existing_prefix=
    if [ "$existing_target" != "$modules" ] && [ "$existing_prefix" != "$resolved_prefix" ]; then
      echo 'Error: node_modules points to a different installation. Review that link before changing it.' >&2
      exit 1
    fi
  fi
  cp package.json package-lock.json "$resolved_prefix/"
  npm ci --prefix "$resolved_prefix"
  if [ ! -L node_modules ]; then
    ln -s "$modules" node_modules
  fi
else
  npm ci
  modules="$root/node_modules"
fi

git config --local rug.nodeExecutable "$(command -v node)"
git config --local rug.nodeModules "$modules"
echo 'Installed rumdl and recorded its Node.js runtime for Git hooks.'
