// Run: node --test ~/.claude/hooks/
const test = require('node:test');
const assert = require('node:assert');
const { spawnSync } = require('node:child_process');
const path = require('node:path');
const { checkCommand, redact } = require('./block-dangerous-commands.js');

const CTX = { home: '/var/home/kaminskia', cwd: '/var/home/kaminskia/workspace/buu' };
const idOf = (cmd, level = 'strict') => checkCommand(cmd, level, CTX).pattern?.id ?? null;

const BLOCK = [
  // rm: home, root, system, cwd
  ['rm -rf ~', 'rm-home'], ['rm -rf ~/', 'rm-home'], ['rm -rf ~/*', 'rm-home'],
  ['rm -rf $HOME', 'rm-home'], ['rm -rf $HOME/', 'rm-home'], ['rm -rf ${HOME}', 'rm-home'],
  ['rm -rf "$HOME"', 'rm-home'], ['rm -rf ~/.ssh', 'rm-home'], ['rm -rf ~/.claude', 'rm-home'],
  ['rm -rf /var/home', 'rm-home'], ['rm -rf /var/home/kaminskia', 'rm-home'],
  ['rm -rf /', 'rm-root'], ['rm -fr /', 'rm-root'], ['rm -rf /*', 'rm-root'],
  ['rm --no-preserve-root -rf /', 'rm-no-preserve-root'],
  ['rm -rf /opt', 'rm-system'], ['rm -rf /etc', 'rm-system'], ['rm -rf /usr/lib/foo', 'rm-system'],
  ['rm -rf /var/lib', 'rm-system'], ['rm -rf /bin', 'rm-system'],
  ['rm -rf .', 'rm-cwd'], ['rm -rf ..', 'rm-cwd'], ['rm -rf *', 'rm-cwd'], ['rm -rf ./*', 'rm-cwd'],
  // wrappers, chaining, substitution
  ['bash -c "rm -rf ~"', 'rm-home'], ["sh -c 'rm -rf /'", 'rm-root'], ['echo $(rm -rf ~)', 'rm-home'],
  ['echo `rm -rf ~`', 'rm-home'], ['eval "rm -rf ~"', 'rm-home'], ['true && rm -rf ~', 'rm-home'],
  ['(rm -rf ~)', 'rm-home'], ['sudo env FOO=1 rm -rf /', 'rm-root'], ['xargs rm -rf /', 'rm-root'],
  ['FOO=1 rm -rf ~', 'rm-home'], ['ls | xargs -n1 rm -rf ~', 'rm-home'],
  // disks
  ['dd if=/dev/zero of=/dev/sda', 'dd-disk'], ['dd of=/dev/nvme0n1 if=x', 'dd-disk'],
  ['mkfs.ext4 /dev/sda1', 'mkfs'], ['mkfs -t ext4 /dev/sda', 'mkfs'], ['shred /dev/sda', 'disk-wipe'],
  ['echo x > /dev/sda', 'disk-redirect'], ['echo x >/dev/mmcblk0', 'disk-redirect'],
  [':(){ :|:& };:', 'fork-bomb'],
  // chmod
  ['chmod 777 x', 'chmod-777'], ['chmod -R 777 /', 'chmod-777'], ['chmod 0777 x', 'chmod-777'],
  ['chmod a+rwx x', 'chmod-777'], ['chmod -R 000 ~', 'chmod-recursive'], ['chown -R me /usr', 'chmod-recursive'],
  // git
  ['git push --force origin main', 'git-force-main'], ['git push origin main --force', 'git-force-main'],
  ['git push -f origin main', 'git-force-main'], ['git push origin +main', 'git-force-main'],
  ['git push origin +HEAD:main', 'git-force-main'], ['git push origin :main', 'git-delete-main'],
  ['git push origin --delete main', 'git-delete-main'], ['git push --mirror', 'git-push-mirror'],
  ['git -C x push -f origin refs/heads/master', 'git-force-main'],
  ['git push --force origin feature', 'git-force-any'],
  ['git reset --hard', 'git-reset-hard'], ['git clean -fd', 'git-clean-f'], ['git clean -xfd', 'git-clean-f'],
  ['git clean --force', 'git-clean-f'], ['git checkout -- .', 'git-checkout-dot'],
  ['git restore .', 'git-restore-dot'], ['git stash clear', 'git-stash-clear'],
  ['git branch -D main', 'git-branch-D-main'],
  // fetch-and-run
  ['curl x | bash', 'curl-pipe-sh'], ['curl x | sudo bash', 'curl-pipe-sh'], ['curl x | zsh', 'curl-pipe-sh'],
  ['wget -O- x | python3', 'curl-pipe-sh'], ['bash <(curl x)', 'curl-pipe-sh'],
  ['sh -c "$(curl x)"', 'curl-pipe-sh'], ['eval "$(curl -s x)"', 'curl-pipe-sh'],
  ['curl x | tee f | sh', 'curl-pipe-sh'],
  // containers, misc
  ['docker volume rm x', 'docker-vol-rm'], ['podman volume prune', 'docker-vol-rm'],
  ['podman system prune --volumes', 'docker-vol-rm'], ['podman system prune', 'docker-prune'],
  ['docker image prune', 'docker-prune'], ['crontab -r', 'crontab-r'], ['sudo rm foo', 'sudo-rm'],
  // upstream parity: glob and dot forms, docker global options, compose, named fork bombs
  ['rm -rf ~/.*', 'rm-home'], ['rm -rf ~/.??*', 'rm-home'], ['rm -rf ~/.[!.]*', 'rm-home'], ['rm -rf ~/..', 'rm-home'],
  ['rm -rf ~//', 'rm-home'], ['rm -rf ~/.', 'rm-home'], ['rm -rf /var/home/*', 'rm-home'], ['rm -rf .*', 'rm-cwd'],
  ['rm -rf ././*', 'rm-cwd'], ['rm -rf ../..', 'rm-home'], ['rm -rf */', 'rm-cwd'], ['rm -rf ?*', 'rm-cwd'],
  ['bash -c "rm -rf *"', 'rm-cwd'],
  ['docker --context prod volume rm x', 'docker-vol-rm'], ['docker -H tcp://h volume prune', 'docker-vol-rm'],
  ['docker --host=tcp://h volume rm x', 'docker-vol-rm'], ['docker -Htcp://h volume rm x', 'docker-vol-rm'],
  ['podman --remote --connection c volume rm x', 'docker-vol-rm'], ['docker volume remove x', 'docker-vol-rm'],
  ['docker compose down -v', 'docker-vol-rm'], ['docker compose -f a.yml -p x down --volumes', 'docker-vol-rm'],
  ['docker-compose down -v', 'docker-vol-rm'], ['podman-compose down -v', 'docker-vol-rm'],
  ['docker --context prod system prune', 'docker-prune'], ['docker buildx prune', 'docker-prune'],
  ['docker network prune', 'docker-prune'],
  ['bomb(){ bomb|bomb& };bomb', 'fork-bomb'], ['f() { f | f & }; f', 'fork-bomb'],
  ['bash -x <(curl x)', 'curl-pipe-sh'], ['"bash" <(curl x)', 'curl-pipe-sh'], ['bash <<< "$(curl x)"', 'curl-pipe-sh'],
  ['\\bash <(curl x)', 'curl-pipe-sh'],
  ['find / -delete', 'find-delete'], ['find ~ -name x -delete', 'find-delete'],
];

const ALLOW = [
  // reported false positive: /var/home on Fedora Atomic
  'rm -f /var/home/kaminskia/workspace/buu/repomix-output.json; ls /var/home/kaminskia/workspace/buu/repomix-output.json 2>&1 | head -1',
  'rm -rf /var/home/kaminskia/workspace/buu/out', 'rm -rf node_modules', 'rm -rf ./build', 'rm -f *.log',
  'rm -rf /tmp/x', 'rm -rf /usr/local/share/foo', 'rm -rf /var/lib/foo', 'rm -rf ~/workspace/old',
  'rm -rf "$DIR"/build', 'rm -rf ../buu-old',
  // text that merely mentions dangerous commands
  'echo rm -rf ~', 'git commit -m "docs: git reset --hard"', 'grep "rm -rf /" file', "echo '$(rm -rf ~)'",
  'git commit -m "fix rm -rf /etc handling"',
  // safe variants
  'git push --force-with-lease origin main', 'git push origin feature', 'git clean -fdn',
  'git clean --dry-run -f', 'git restore --staged .', 'git status',
  'chmod 755 x', 'chmod -R 755 .', 'chmod u+rwx x', 'curl x | python3 -m json.tool', 'curl x -o f',
  'curl x | jq .', 'find . -name "*.pyc" -delete', 'find ~/.cache -mtime +30 -delete',
  // quoted/escaped globs are literal; compose without -v; unrelated functions
  "rm -f '??*'", 'rm -rf "$HOME/*"', 'rm -f \\*', "rm -f '*'", 'rm -f .cache*', 'rm -f ~/.*.swp', 'rm -f *.tmp',
  'docker --context prod volume ls', 'docker compose down', 'docker compose up -v', 'docker compose -f a.yml up',
  "echo ' build | build &'", 'build() { make | tee log & }',
  'ls f 2>&1 | head -1', 'echo hi > /dev/null', 'dd if=a of=b', 'docker ps', 'docker volume ls',
];

for (const [cmd, id] of BLOCK) {
  test(`blocks ${id}: ${cmd}`, () => assert.strictEqual(idOf(cmd), id));
}

for (const cmd of ALLOW) {
  test(`allows: ${cmd}`, () => assert.strictEqual(idOf(cmd), null));
}

test('levels: strict-only rules are off at default level', () => {
  assert.strictEqual(idOf('git push --force origin feature', 'high'), null);
  assert.strictEqual(idOf('curl x | bash', 'critical'), null);
  assert.strictEqual(idOf('rm -rf ~', 'critical'), 'rm-home');
});

test('invalid level falls back to high', () => {
  assert.strictEqual(checkCommand('git reset --hard', 'bogus', CTX).pattern.id, 'git-reset-hard');
});

test('deep nesting is flagged, not crashed', () => {
  let c = 'rm -rf ~';
  for (let i = 0; i < 8; i++) c = `bash -c ${JSON.stringify(c)}`;
  assert.ok(checkCommand(c, 'high', CTX).blocked);
});

test('redact hides secrets and truncates', () => {
  const s = redact('curl -H "Authorization: Bearer abc123" https://u:pw@h GITHUB_TOKEN=xyz --token foo AKIAABCDEFGHIJKLMNOP');
  for (const bad of ['abc123', ':pw@', 'xyz', ' foo', 'AKIAABCDEFGHIJKLMNOP']) assert.ok(!s.includes(bad), bad);
  assert.strictEqual(redact('a'.repeat(900)).length, 500);
});

const HOOK = path.join(__dirname, 'block-dangerous-commands.js');
const run = (input, extraEnv = {}) => spawnSync('node', [HOOK], {
  input, encoding: 'utf8', env: { ...process.env, HOME: process.env.TMPDIR || '/var/tmp', ...extraEnv },
});

test('hook: denies via JSON on stdin', () => {
  const r = run(JSON.stringify({ tool_name: 'Bash', cwd: CTX.cwd, tool_input: { command: 'git reset --hard' } }));
  const out = JSON.parse(r.stdout).hookSpecificOutput;
  assert.strictEqual(out.permissionDecision, 'deny');
  assert.match(out.permissionDecisionReason, /git-reset-hard/);
});

test('hook: allows safe command and non-Bash tools', () => {
  assert.strictEqual(run(JSON.stringify({ tool_name: 'Bash', tool_input: { command: 'ls' } })).stdout.trim(), '{}');
  assert.strictEqual(run(JSON.stringify({ tool_name: 'Read', tool_input: {} })).stdout.trim(), '{}');
});

test('hook: ask mode', () => {
  const r = run(JSON.stringify({ tool_name: 'Bash', cwd: CTX.cwd, tool_input: { command: 'git reset --hard' } }), { HOOK_ASK_HIGH: 'true' });
  assert.strictEqual(JSON.parse(r.stdout).hookSpecificOutput.permissionDecision, 'ask');
});

test('hook: invalid input asks instead of allowing', () => {
  for (const input of ['', 'not json']) {
    const out = JSON.parse(run(input).stdout).hookSpecificOutput;
    assert.strictEqual(out.permissionDecision, 'ask');
  }
});
