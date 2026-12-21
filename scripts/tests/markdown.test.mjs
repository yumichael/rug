import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { copyFileSync, mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import test from 'node:test';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('../../', import.meta.url));
const modules = resolve(root, 'node_modules');

test('the real staged runner checks indexed math and ignores unchanged math', () => {
  // Stub only Git reads; execute the real runner, parser, and rumdl. No Git mutations.
  const directory = mkdtempSync(join(tmpdir(), 'rug-markdown-test-'));
  try {
    const stub = join(directory, process.platform === 'win32' ? 'git.cmd' : 'git');
    if (process.platform === 'win32') return; // Hooks and this executable stub target POSIX.
    writeFileSync(stub, `#!${process.execPath}\nconst a=process.argv.slice(2);\nconst files=JSON.parse(process.env.RUG_TEST_FILES);\nlet out='';\nif(a[0]==='diff') out=JSON.parse(process.env.RUG_TEST_STAGED).join('\\0')+'\\0';\nelse if(a.includes('--ignored')) out='';\nelse if(a.includes('--stage')) out=Object.keys(files).map(p=>'100644 '+'a'.repeat(40)+' 0\\t'+p).join('\\0')+'\\0';\nelse if(a[0]==='show') out=files[a[1].slice(1)];\nelse throw Error('Unexpected Git read: '+a.join(' '));\nprocess.stdout.write(out);\n`, { mode: 0o755 });
    const run = (files, staged) => spawnSync(process.execPath, ['scripts/markdown.mjs', '--staged'], {
      cwd: root, encoding: 'utf8', env: {
        ...process.env, PATH: `${directory}:${process.env.PATH}`, RUG_NODE_MODULES: modules,
        RUG_TEST_FILES: JSON.stringify(files), RUG_TEST_STAGED: JSON.stringify(staged),
      },
    });
    const invalid = '# Test\n\nword-$H$\n';
    const bad = run({ 'README.md': invalid }, ['README.md']);
    assert.equal(bad.status, 1, bad.stderr);
    assert.match(bad.stderr, /README.md:3: \[delimiter-adjacency\]/);
    const good = run({ 'README.md': '# Test\n\npre- $H$-post.\n', 'unchanged.md': invalid }, ['README.md']);
    assert.equal(good.status, 0, good.stderr);
    assert.doesNotMatch(good.stderr, /delimiter-adjacency/);
    const syntax = run({ 'README.md': '# Test\n\n$\\unknownRugCommand{x}$\n' }, ['README.md']);
    assert.equal(syntax.status, 1, syntax.stderr);
    assert.match(syntax.stderr, /README\.md:3: \[katex-render\]/);
    const unchangedSyntax = run({ 'README.md': '# Test\n\n$H$\n', 'unchanged.md': '# Invalid\n\n$\\unknownRugCommand{x}$\n' }, ['README.md']);
    assert.equal(unchangedSyntax.status, 0, unchangedSyntax.stderr);
    assert.doesNotMatch(unchangedSyntax.stderr, /katex-render/);
    const links = run({ 'README.md': '# Test\n\n[Missing](missing.md)\n' }, []);
    assert.equal(links.status, 1, links.stderr);
    assert.match(links.stderr, /MD057/);
    const nonMarkdown = run({
      'README.md': '# Test\n\n[Script](scripts/app.js) and [Docs](docs/).\n',
      'scripts/app.js': 'export const value = 1;\n',
      'docs/page.md': '# Page\n',
    }, ['README.md']);
    assert.equal(nonMarkdown.status, 0, nonMarkdown.stderr);
  } finally {
    rmSync(directory, { recursive: true, force: true });
  }
});

test('the working-tree runner renders selected Markdown using external npm modules', () => {
  if (process.platform === 'win32') return; // Executable Git stub targets POSIX.
  const directory = mkdtempSync(join(tmpdir(), 'rug-markdown-working-'));
  try {
    // This fixture deliberately has no node_modules. Use the explicitly selected
    // modules directory, just as an external installation or PR snapshot does.
    mkdirSync(join(directory, 'scripts'));
    copyFileSync(join(root, 'scripts/markdown.mjs'), join(directory, 'scripts/markdown.mjs'));
    copyFileSync(join(root, '.rumdl.toml'), join(directory, '.rumdl.toml'));
    writeFileSync(join(directory, 'README.md'), '# Test\n\npre- $H$-post.\n');
    writeFileSync(join(directory, 'invalid.md'), '# Invalid\n\n$\\unknownRugCommand{x}$\n');
    writeFileSync(join(directory, 'git'), `#!${process.execPath}\nif(process.argv[2]!=='ls-files') throw Error('Unexpected Git read');\nprocess.stdout.write('README.md\\0invalid.md\\0');\n`, { mode: 0o755 });
    const run = (...args) => spawnSync(process.execPath, ['scripts/markdown.mjs', '--check', ...args], {
      cwd: directory, encoding: 'utf8', env: {
        ...process.env, PATH: `${directory}:${process.env.PATH}`, RUG_NODE_MODULES: modules,
      },
    });
    const selected = run('README.md');
    assert.equal(selected.status, 0, selected.stderr);
    const full = run();
    assert.equal(full.status, 1, full.stderr);
    assert.match(full.stderr, /invalid\.md:3: \[katex-render\]/);
    assert.doesNotMatch(full.stderr, /README\.md:/);
  } finally {
    rmSync(directory, { recursive: true, force: true });
  }
});
