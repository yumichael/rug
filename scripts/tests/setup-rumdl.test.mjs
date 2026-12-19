import assert from 'node:assert/strict';
import { execFileSync, spawnSync } from 'node:child_process';
import {
  copyFileSync,
  existsSync,
  mkdirSync,
  mkdtempSync,
  readFileSync,
  readlinkSync,
  realpathSync,
  rmSync,
  symlinkSync,
  writeFileSync,
} from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import test from 'node:test';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('../../', import.meta.url));
const setupScript = join(root, 'scripts/setup-rumdl.sh');

function withFixture(fn) {
  const base = realpathSync(mkdtempSync(join(tmpdir(), 'rug-setup-rumdl-')));
  const repo = join(base, 'repo');
  const bin = join(base, 'bin');
  const log = join(base, 'npm.log');
  mkdirSync(join(repo, 'scripts'), { recursive: true });
  mkdirSync(bin, { recursive: true });
  copyFileSync(setupScript, join(repo, 'scripts/setup-rumdl.sh'));
  writeFileSync(join(repo, 'package.json'), '{"name":"fixture"}\n');
  writeFileSync(join(repo, 'package-lock.json'), '{"lockfileVersion":3}\n');
  writeFileSync(join(bin, 'node'), '#!/bin/sh\nexit 0\n', { mode: 0o755 });
  writeFileSync(
    join(bin, 'npm'),
    `#!/bin/sh\nprintf '%s\\n' "$*" >> "${log}"\n`,
    { mode: 0o755 },
  );
  execFileSync('git', ['init', '-q', repo]);

  const runSetup = (extraEnv = {}) => {
    const env = { ...process.env, PATH: `${bin}:${process.env.PATH}` };
    delete env.RUG_NPM_PREFIX;
    Object.assign(env, extraEnv);
    return spawnSync(join(repo, 'scripts/setup-rumdl.sh'), [], {
      cwd: repo,
      encoding: 'utf8',
      env,
    });
  };

  const gitConfig = (key) =>
    execFileSync('git', ['-C', repo, 'config', '--local', '--get', key], {
      encoding: 'utf8',
    }).trim();

  const npmCalls = () =>
    existsSync(log) ? readFileSync(log, 'utf8').trim().split('\n') : [];

  try {
    fn({ base, repo, bin, runSetup, gitConfig, npmCalls });
  } finally {
    rmSync(base, { recursive: true, force: true });
  }
}

test('explicit RUG_NPM_PREFIX installs externally and creates the symlink', { skip: process.platform === 'win32' }, () => {
  withFixture(({ base, repo, bin, runSetup, gitConfig, npmCalls }) => {
    const prefix = join(base, 'external-npm');
    const result = runSetup({ RUG_NPM_PREFIX: prefix });
    assert.equal(result.status, 0, result.stderr);
    assert.deepEqual(npmCalls(), [`ci --prefix ${prefix}`]);
    assert.equal(readlinkSync(join(repo, 'node_modules')), join(prefix, 'node_modules'));
    assert.equal(readFileSync(join(prefix, 'package.json'), 'utf8'), '{"name":"fixture"}\n');
    assert.equal(readFileSync(join(prefix, 'package-lock.json'), 'utf8'), '{"lockfileVersion":3}\n');
    assert.equal(gitConfig('rug.nodeExecutable'), join(bin, 'node'));
    assert.equal(gitConfig('rug.nodeModules'), join(prefix, 'node_modules'));
  });
});

test('infers RUG_NPM_PREFIX from an existing node_modules symlink', { skip: process.platform === 'win32' }, () => {
  withFixture(({ base, repo, runSetup, gitConfig, npmCalls }) => {
    const prefix = join(base, 'external-npm');
    const modules = join(prefix, 'node_modules');
    mkdirSync(modules, { recursive: true });
    symlinkSync(modules, join(repo, 'node_modules'));

    const result = runSetup();
    assert.equal(result.status, 0, result.stderr);
    assert.deepEqual(npmCalls(), [`ci --prefix ${prefix}`]);
    assert.equal(readlinkSync(join(repo, 'node_modules')), modules);
    assert.equal(gitConfig('rug.nodeModules'), modules);
  });
});

test('infers RUG_NPM_PREFIX when linked node_modules is missing inside an existing prefix', { skip: process.platform === 'win32' }, () => {
  withFixture(({ base, repo, runSetup, gitConfig, npmCalls }) => {
    const prefix = join(base, 'external-npm');
    const modules = join(prefix, 'node_modules');
    mkdirSync(prefix, { recursive: true });
    symlinkSync(modules, join(repo, 'node_modules'));

    const result = runSetup();
    assert.equal(result.status, 0, result.stderr);
    assert.deepEqual(npmCalls(), [`ci --prefix ${prefix}`]);
    assert.equal(gitConfig('rug.nodeModules'), modules);
  });
});

test('rejects uninferable and invalid node_modules symlinks', { skip: process.platform === 'win32' }, () => {
  const cases = [
    { name: 'relative target', setup: (_base, repo) => symlinkSync('../ext/node_modules', join(repo, 'node_modules')) },
    { name: 'non-node_modules target', setup: (base, repo) => {
      const target = join(base, 'other');
      mkdirSync(target, { recursive: true });
      symlinkSync(target, join(repo, 'node_modules'));
    } },
    { name: 'missing parent directory', setup: (base, repo) => symlinkSync(join(base, 'missing', 'node_modules'), join(repo, 'node_modules')) },
    { name: 'chained symlink', setup: (base, repo) => {
      const prefix = join(base, 'external-npm');
      const real = join(base, 'real-modules');
      mkdirSync(prefix, { recursive: true });
      mkdirSync(real, { recursive: true });
      symlinkSync(real, join(prefix, 'node_modules'));
      symlinkSync(join(prefix, 'node_modules'), join(repo, 'node_modules'));
    } },
    { name: 'self-referencing symlink', setup: (_base, repo) => {
      symlinkSync(join(repo, 'node_modules'), join(repo, 'node_modules'));
    } },
  ];

  for (const { name, setup } of cases) {
    withFixture(({ base, repo, runSetup, npmCalls }) => {
      setup(base, repo);
      const result = runSetup();
      assert.equal(result.status, 1, `${name}: expected failure`);
      assert.match(result.stderr, /could not infer RUG_NPM_PREFIX/, name);
      assert.deepEqual(npmCalls(), [], name);
    });
  }
});

test('infers and matches RUG_NPM_PREFIX through a non-canonical parent symlink', { skip: process.platform === 'win32' }, () => {
  withFixture(({ base, repo, runSetup, gitConfig, npmCalls }) => {
    const realPrefix = join(base, 'real-npm');
    const aliasPrefix = join(base, 'alias-npm');
    mkdirSync(join(realPrefix, 'node_modules'), { recursive: true });
    symlinkSync(realPrefix, aliasPrefix);
    symlinkSync(`${join(aliasPrefix, 'node_modules')}/`, join(repo, 'node_modules'));

    const inferred = runSetup();
    assert.equal(inferred.status, 0, inferred.stderr);
    const explicit = runSetup({ RUG_NPM_PREFIX: realPrefix });
    assert.equal(explicit.status, 0, explicit.stderr);
    assert.deepEqual(npmCalls(), [`ci --prefix ${realPrefix}`, `ci --prefix ${realPrefix}`]);
    assert.equal(gitConfig('rug.nodeModules'), join(realPrefix, 'node_modules'));
  });
});

test('rejects RUG_NPM_PREFIX resolving to the repository root', { skip: process.platform === 'win32' }, () => {
  withFixture(({ base, repo, runSetup, npmCalls }) => {
    const aliasRepo = join(base, 'repo-alias');
    symlinkSync(repo, aliasRepo);

    for (const prefix of [`${repo}/`, aliasRepo]) {
      const result = runSetup({ RUG_NPM_PREFIX: prefix });
      assert.equal(result.status, 1, `expected failure for ${prefix}`);
      assert.match(result.stderr, /dedicated external directory/);
    }
    assert.deepEqual(npmCalls(), []);
  });
});

test('rejects an explicit RUG_NPM_PREFIX whose node_modules is a symlink', { skip: process.platform === 'win32' }, () => {
  for (const withRepoLink of [false, true]) {
    withFixture(({ base, repo, runSetup, npmCalls }) => {
      const prefix = join(base, 'external-npm');
      const real = join(base, 'real-modules');
      mkdirSync(prefix, { recursive: true });
      mkdirSync(real, { recursive: true });
      symlinkSync(real, join(prefix, 'node_modules'));
      if (withRepoLink) {
        symlinkSync(join(prefix, 'node_modules'), join(repo, 'node_modules'));
      }

      const result = runSetup({ RUG_NPM_PREFIX: prefix });
      assert.equal(result.status, 1);
      assert.match(result.stderr, /external node_modules is a symbolic link/);
      assert.deepEqual(npmCalls(), []);
      assert.equal(existsSync(join(prefix, 'package.json')), false);
    });
  }
});

test('rejects an explicit RUG_NPM_PREFIX that differs from the existing symlink', { skip: process.platform === 'win32' }, () => {
  withFixture(({ base, repo, runSetup, npmCalls }) => {
    const first = join(base, 'first');
    const second = join(base, 'second');
    mkdirSync(join(first, 'node_modules'), { recursive: true });
    symlinkSync(join(first, 'node_modules'), join(repo, 'node_modules'));

    const result = runSetup({ RUG_NPM_PREFIX: second });
    assert.equal(result.status, 1);
    assert.match(result.stderr, /different installation/);
    assert.deepEqual(npmCalls(), []);
  });
});

test('installs locally when neither RUG_NPM_PREFIX nor symlink is present', { skip: process.platform === 'win32' }, () => {
  withFixture(({ repo, runSetup, gitConfig, npmCalls }) => {
    const result = runSetup();
    assert.equal(result.status, 0, result.stderr);
    assert.deepEqual(npmCalls(), ['ci']);
    assert.equal(existsSync(join(repo, 'node_modules')), false);
    assert.equal(gitConfig('rug.nodeModules'), join(repo, 'node_modules'));
  });
});
