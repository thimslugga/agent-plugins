#!/usr/bin/env node
/**
 * Block Dangerous Commands - PreToolUse Hook for Bash
 * Blocks dangerous commands before execution. Logs to: ~/.claude/logs/hooks/
 *
 * The command is parsed like a shell would (quotes, ; && || | & separators,
 * $(...), backticks, <(...), bash -c / eval, sudo/env/xargs wrappers). Rules
 * run on the parsed argv, not on the raw string, so text inside quotes
 * (echo, commit messages, grep patterns) is never matched. rm targets are
 * resolved to absolute paths (~, $HOME, cwd, symlinks such as /home ->
 * /var/home) before they are compared with protected locations.
 *
 * SAFETY_LEVEL: 'critical' | 'high' | 'strict' (default: 'high')
 *   critical - Only catastrophic: rm of /, home, system dirs or cwd, dd/mkfs on disks
 *   high     - + risky: force push main, curl|sh, git reset --hard, volume deletion
 *   strict   - + cautionary: any force push, sudo rm, prune commands
 * Override via HOOK_SAFETY_LEVEL in the hook command; invalid values fall
 * back to the default.
 *
 * Ask mode (opt-in, per level): set HOOK_ASK_CRITICAL / HOOK_ASK_HIGH /
 * HOOK_ASK_STRICT to the literal string "true" in the hook command to have
 * that level prompt the user ("ask") instead of blocking outright ("deny").
 * e.g. "command": "HOOK_ASK_STRICT=true node /path/to/block-dangerous-commands.js"
 *
 * If the hook itself fails (unreadable input, internal error) it answers
 * "ask" so the command is not silently allowed unchecked.
 *
 * Limits: a parser cannot see through everything (variables that expand to
 * paths, scripts that call rm, `find | xargs rm` with computed input,
 * heredocs). Treat this as a guardrail for mistakes, not a security boundary.
 *
 * Wire it up in settings.json:
 * {
 *   "hooks": {
 *     "PreToolUse": [{
 *       "matcher": "Bash",
 *       "hooks": [{ "type": "command", "command": "node /path/to/block-dangerous-commands.js" }]
 *     }]
 *   }
 * }
 */

const fs = require('fs');
const os = require('os');
const path = require('path');

const DEFAULT_SAFETY_LEVEL = 'high';
const SAFETY_LEVEL = ['critical', 'high', 'strict'].includes(process.env.HOOK_SAFETY_LEVEL)
  ? process.env.HOOK_SAFETY_LEVEL
  : DEFAULT_SAFETY_LEVEL;

// Ask mode per level: if true, prompts the user instead of blocking outright.
const envBool = (key, fallback) => key in process.env ? process.env[key] === 'true' : fallback;

const ASK = {
  critical: envBool('HOOK_ASK_CRITICAL', false),
  high:     envBool('HOOK_ASK_HIGH', false),
  strict:   envBool('HOOK_ASK_STRICT', false),
};

const LEVELS = { critical: 1, high: 2, strict: 3 };
const TAGS = { critical: 'CRITICAL', high: 'HIGH', strict: 'STRICT' };
const HOME = process.env.HOME || os.homedir();
const LOG_DIR = path.join(HOME, '.claude', 'logs', 'hooks');

// ---------------------------------------------------------------- logging

function redact(s) {
  return String(s)
    .replace(/(\b\w*(?:TOKEN|SECRET|PASSWORD|PASSWD|API_?KEY|ACCESS_?KEY|CREDENTIALS?)\w*=)(?:"[^"]*"|'[^']*'|\S+)/gi, '$1[REDACTED]')
    .replace(/(authorization:\s*(?:bearer|basic|token)?\s*)[^\s"']+/gi, '$1[REDACTED]')
    .replace(/(x-api-key:\s*)[^\s"']+/gi, '$1[REDACTED]')
    .replace(/(--?(?:token|password|passwd|secret|api-key)[= ])\S+/gi, '$1[REDACTED]')
    .replace(/(:\/\/[^\s:@/]+:)[^\s@/]+@/g, '$1[REDACTED]@')
    .replace(/\b(?:AKIA|ASIA)[0-9A-Z]{16}\b|\bgh[pousr]_[A-Za-z0-9]{20,}\b|\bsk-[A-Za-z0-9_-]{20,}\b/g, '[REDACTED]')
    .slice(0, 500);
}

function log(data) {
  try {
    if (!fs.existsSync(LOG_DIR)) fs.mkdirSync(LOG_DIR, { recursive: true });
    const file = path.join(LOG_DIR, `${new Date().toISOString().slice(0, 10)}.jsonl`);
    fs.appendFileSync(file, JSON.stringify({ ts: new Date().toISOString(), ...data }) + '\n');
  } catch {}
}

// ----------------------------------------------------------- shell parser

const MAX_DEPTH = 5;

// Index of the ')' matching the '(' at s[open]; s.length if unterminated.
function matchParen(s, open) {
  let depth = 0;
  let q = '';
  for (let j = open; j < s.length; j++) {
    const ch = s[j];
    if (q) {
      if (ch === '\\' && q === '"') j++;
      else if (ch === q) q = '';
      continue;
    }
    if (ch === "'" || ch === '"') q = ch;
    else if (ch === '\\') j++;
    else if (ch === '(') depth++;
    else if (ch === ')' && --depth === 0) return j;
  }
  return s.length;
}

// Glob characters that the shell does not expand (quoted or backslash-escaped)
// are stored as private-use characters so rules never read them as globs.
const GLOB_MASK = { '*': '\uE001', '?': '\uE002', '[': '\uE003' };
const maskGlob = (c) => GLOB_MASK[c] || c;
const unmaskGlob = (s) => s.replace(/[\uE001-\uE003]/g, c => ({ '\uE001': '*', '\uE002': '?', '\uE003': '[' })[c]);

// Split a command line into segments of unquoted words plus the text of any
// command substitutions ($(...), `...`, <(...), >(...)) found outside single quotes.
function parseShell(src) {
  const segments = [];
  const subs = [];
  let words = [];
  let buf = '';
  let inWord = false;
  let q = '';
  let segStart = 0;

  const endWord = () => {
    if (inWord) words.push(buf);
    buf = '';
    inWord = false;
  };
  const endSeg = (i, sep) => {
    endWord();
    if (words.length) segments.push({ words, raw: src.slice(segStart, i), sep });
    words = [];
    segStart = i + 1;
  };
  const takeParen = (i) => {            // src[i] === '('
    const end = matchParen(src, i);
    subs.push(src.slice(i + 1, end));
    return end;
  };
  const takeTick = (i) => {             // src[i] === '`'
    let j = i + 1;
    while (j < src.length && src[j] !== '`') j += src[j] === '\\' ? 2 : 1;
    subs.push(src.slice(i + 1, j));
    return j;
  };

  for (let i = 0; i < src.length; i++) {
    const c = src[i];
    if (q === "'") {
      if (c === "'") q = ''; else buf += maskGlob(c);
      continue;
    }
    if (q === '"') {
      if (c === '"') q = '';
      else if (c === '\\' && i + 1 < src.length) buf += maskGlob(src[++i]);
      else if (c === '$' && src[i + 1] === '(') i = takeParen(i + 1);
      else if (c === '`') i = takeTick(i);
      else buf += maskGlob(c);
      continue;
    }
    if (c === "'" || c === '"') { q = c; inWord = true; continue; }
    if (c === '\\') {
      if (src[i + 1] === '\n') i++;
      else if (i + 1 < src.length) { buf += maskGlob(src[++i]); inWord = true; }
      continue;
    }
    if ((c === '$' || c === '<' || c === '>') && src[i + 1] === '(') { i = takeParen(i + 1); inWord = true; continue; }
    if (c === '`') { i = takeTick(i); inWord = true; continue; }
    if (c === '#' && !inWord) { while (i + 1 < src.length && src[i + 1] !== '\n') i++; continue; }
    if (c === '\n' || c === ';') { endSeg(i, ';'); continue; }
    if (c === ' ' || c === '\t' || c === '\r') { endWord(); continue; }
    if (c === '|') {
      if (src[i + 1] === '|') { i++; endSeg(i, '||'); }
      else { if (src[i + 1] === '&') i++; endSeg(i, '|'); }
      continue;
    }
    if (c === '&') {
      const prev = src[i - 1];
      const next = src[i + 1];
      if (prev === '>' || prev === '<' || next === '>') { buf += c; inWord = true; continue; }
      if (next === '&') { i++; endSeg(i, '&&'); } else endSeg(i, '&');
      continue;
    }
    if (c === '(' || c === ')') { endSeg(i, ';'); continue; }
    buf += c;
    inWord = true;
  }
  endSeg(src.length, ';');
  return { segments, subs };
}

// ---------------------------------------------------------------- helpers

const KEYWORDS = new Set(['{', '}', '!', 'if', 'then', 'else', 'elif', 'do', 'while', 'until', 'time']);
const WRAPPERS = new Set(['sudo', 'doas', 'env', 'command', 'exec', 'builtin', 'nohup', 'nice', 'ionice',
  'timeout', 'xargs', 'stdbuf', 'setsid', 'chronic']);
const WRAPPER_OPT_ARGS = {
  sudo: ['-u', '-g', '-C', '-h', '-p', '-r', '-t', '-U', '-D', '-R'],
  doas: ['-u', '-C'],
  env: ['-u', '-C', '-S'],
  nice: ['-n'],
  ionice: ['-c', '-n', '-p'],
  timeout: ['-s', '-k'],
  xargs: ['-I', '-n', '-P', '-L', '-s', '-d', '-E', '-a'],
};
const ASSIGN_RE = /^[A-Za-z_]\w*=/;

// Strip leading VAR=val, shell keywords and wrapper commands (sudo, env, xargs...).
function unwrap(words) {
  let i = 0;
  let elevated = false;
  for (;;) {
    while (i < words.length && (KEYWORDS.has(words[i]) || ASSIGN_RE.test(words[i]))) i++;
    if (i >= words.length) return null;
    const name = path.basename(words[i]);
    if (!WRAPPERS.has(name)) return { cmd: name, args: words.slice(i + 1), elevated };
    if (name === 'sudo' || name === 'doas') elevated = true;
    i++;
    const takesArg = WRAPPER_OPT_ARGS[name] || [];
    while (i < words.length) {
      const w = words[i];
      if (takesArg.includes(w)) { i += 2; continue; }
      if (w === '--') { i++; break; }
      if (w.startsWith('-') && w !== '-') { i++; continue; }
      break;
    }
    if (name === 'timeout') i++;        // DURATION
  }
}

function splitArgs(args) {
  const flags = [];
  const operands = [];
  let done = false;
  for (const a of args) {
    if (done) operands.push(a);
    else if (a === '--') done = true;
    else if (a.startsWith('-') && a.length > 1) flags.push(a);
    else operands.push(a);
  }
  return { flags, operands };
}

const hasShort = (flags, ch) => flags.some(f => /^-[^-]/.test(f) && f.slice(1).includes(ch));

// realpath of the longest existing prefix, plus the non-existent remainder.
function realish(p) {
  let cur = p;
  let rest = '';
  while (cur !== '/' && cur !== '.') {
    try { return path.join(fs.realpathSync(cur), rest); }
    catch { rest = path.join(path.basename(cur), rest); cur = path.dirname(cur); }
  }
  return path.join(cur, rest);
}

const DISK_RE = /^\/dev\/(sd[a-z]|nvme\d|hd[a-z]|vd[a-z]|xvd[a-z]|mmcblk\d|md\d|dm-\d|mapper\/|disk\/)/;

const PROTECTED_EXACT = new Set(['/bin', '/boot', '/dev', '/etc', '/home', '/lib', '/lib64', '/media', '/mnt',
  '/opt', '/proc', '/root', '/run', '/sbin', '/srv', '/sys', '/sysroot', '/usr', '/var', '/var/home',
  '/var/lib', '/var/log', '/var/cache', '/var/spool', '/ostree']);
const PROTECTED_TREE = ['/bin', '/boot', '/dev', '/etc', '/lib', '/lib64', '/proc', '/root', '/sbin',
  '/sys', '/sysroot', '/ostree', '/usr'];
const TREE_EXCEPT = ['/usr/local', '/dev/shm'];
const HOME_SUBDIRS = ['.ssh', '.gnupg', '.aws', '.config', '.local', '.claude', '.kube'];

function makeCtx(opts = {}) {
  const home = opts.home || HOME;
  const cwd = opts.cwd || process.cwd();
  return {
    homes: [...new Set([home, realish(home)])],
    cwd,
    cwds: [...new Set([cwd, realish(cwd)])],
  };
}

// Resolve ~, $HOME, ${HOME}; null when the word has other expansions.
function expandTarget(w, home) {
  if (!w) return null;
  let s = w;
  if (s === '~' || s.startsWith('~/')) s = home + s.slice(1);
  else s = s.replace(/^\$\{?HOME\}?(?=\/|$)/, home);
  if (/[$`]/.test(s) || s.startsWith('~')) return null;
  return s;
}

// scope 'full': also protect cwd and sensitive home subdirs (rm).
// scope 'broad': only /, home and system locations (find -delete, chmod -R).
// Globs that match every name, or every hidden name (.*, .??*, .[!.]*), in a directory.
const ALL_GLOB = /^(?:\*+(?:\?\**)?|\?\*+)$/;
const DOT_GLOB = /^\.(?:\?|\*|\[[^\]\s/]*\])+$/;

function classifyPath(word, ctx, scope = 'full') {
  let e = expandTarget(word, ctx.homes[0]);
  if (e == null) return null;
  const base = path.basename(e);
  if (ALL_GLOB.test(base) || DOT_GLOB.test(base)) e = path.dirname(e);   // "dir/*" affects dir's contents
  if (/[*?[]/.test(e)) return null;
  const abs = path.resolve(ctx.cwd, e);
  for (const p of new Set([abs, realish(abs)])) {
    const r = classifyAbs(p, ctx, scope);
    if (r) return r;
  }
  return null;
}

function classifyAbs(p, ctx, scope) {
  if (p === '/') return { id: 'rm-root', reason: 'the root filesystem' };
  if (ctx.homes.includes(p)) return { id: 'rm-home', reason: 'the home directory' };
  if (ctx.homes.some(h => h.startsWith(p + '/'))) return { id: 'rm-home', reason: 'a parent of the home directory' };
  if (PROTECTED_EXACT.has(p)) return { id: 'rm-system', reason: 'a system directory' };
  if (PROTECTED_TREE.some(t => p === t || p.startsWith(t + '/')) &&
      !TREE_EXCEPT.some(x => p.startsWith(x + '/'))) {
    return { id: 'rm-system', reason: 'a system directory' };
  }
  if (scope === 'full') {
    if (ctx.homes.some(h => HOME_SUBDIRS.some(d => p === h + '/' + d))) {
      return { id: 'rm-home', reason: 'a protected home directory' };
    }
    if (ctx.cwds.includes(p)) return { id: 'rm-cwd', reason: 'the current directory' };
    if (ctx.cwds.some(c => c.startsWith(p + '/'))) return { id: 'rm-cwd', reason: 'a parent of the current directory' };
  }
  return null;
}

// ------------------------------------------------------------------ rules

// A function of any name that pipes itself into itself in the background.
// Quoted text and comments are removed first so a message that spells it is not a call.
const stripQuoted = (s) => s.replace(/'[^']*'|"(?:\\[\s\S]|[^"\\])*"/g, '').replace(/(^|\s)#[^\n]*/g, '$1');
// Linear scan: find each "name() {", take the body up to the first "}" (capped),
// and look for name piping into itself with a background "&".
function hasForkBomb(src) {
  const s = stripQuoted(src);
  const defRe = /(?<![^\s;&|({])([^\s;&|(){}<>'"`$=]+)\s*\(\)\s*\{/g;
  let m;
  for (let n = 0; n < 200 && (m = defRe.exec(s)); n++) {
    if (m[1].length > 100) continue;
    const start = defRe.lastIndex;
    const close = s.indexOf('}', start);
    const body = s.slice(start, close < 0 ? start + 2000 : Math.min(close, start + 2000));
    const name = m[1].replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    const pipe = new RegExp('(?<![^\\s;&|{])' + name + '\\s*\\|\\s*' + name + '(?![^\\s;&|}])').exec(body);
    if (pipe && /&(?!&)/.test(body.slice(pipe.index))) return true;
  }
  return false;
}

const SHELL_RE = /^(sh|bash|zsh|dash|ksh|ash|fish)$/;
const OTHER_INTERP_RE = /^(python[\d.]*|perl|ruby|node|php)$/;
const FETCHERS = new Set(['curl', 'wget']);
const SUBST_FETCH_RE = /(\$\(|<\(|`)\s*(sudo\s+)?(curl|wget)\b/;

function checkRedirects(words, add) {
  for (let i = 0; i < words.length; i++) {
    const m = /^&?\d*>>?\|?(.*)$/.exec(words[i]);
    if (!m) continue;
    const target = m[1] || words[i + 1] || '';
    if (DISK_RE.test(target)) add('critical', 'disk-redirect', 'redirect writing to a disk device');
  }
}

function checkGit(args, add) {
  let i = 0;
  while (i < args.length && args[i].startsWith('-')) {
    i += ['-C', '-c', '--git-dir', '--work-tree', '--namespace', '--exec-path'].includes(args[i]) ? 2 : 1;
  }
  const sub = args[i];
  const rest = args.slice(i + 1);
  const { flags, operands } = splitArgs(rest);
  const protectedRef = (r) => /^(refs\/heads\/)?(main|master)$/.test(r);

  switch (sub) {
    case 'push': {
      const refs = operands.slice(1);
      const force = flags.includes('--force') || hasShort(flags, 'f') || refs.some(r => r.startsWith('+'));
      const delFlag = flags.includes('--delete') || hasShort(flags, 'd');
      const dst = r => r.replace(/^\+/, '').split(':').pop();
      const deletesProtected = refs.some(r => (delFlag || r.startsWith(':')) && protectedRef(dst(r)));
      const targetsProtected = refs.some(r => protectedRef(dst(r)));
      if (flags.includes('--mirror')) add('high', 'git-push-mirror', 'git push --mirror overwrites the remote');
      if (deletesProtected) add('high', 'git-delete-main', 'deleting main/master on the remote');
      if (force && targetsProtected) add('high', 'git-force-main', 'force push to main/master');
      if (force) add('strict', 'git-force-any', 'force push (use --force-with-lease)');
      break;
    }
    case 'reset':
      if (rest.includes('--hard')) add('high', 'git-reset-hard', 'git reset --hard loses uncommitted work');
      break;
    case 'clean': {
      const force = flags.includes('--force') || hasShort(flags, 'f');
      const dry = flags.includes('--dry-run') || hasShort(flags, 'n');
      if (force && !dry) add('high', 'git-clean-f', 'git clean -f deletes untracked files');
      break;
    }
    case 'checkout':
      if (rest.includes('.')) add('strict', 'git-checkout-dot', 'git checkout . discards changes');
      break;
    case 'restore':
      if (rest.includes('.') && !flags.includes('--staged') && !hasShort(flags, 'S')) {
        add('strict', 'git-restore-dot', 'git restore . discards changes');
      }
      break;
    case 'branch':
      if (flags.includes('-D') && operands.some(protectedRef)) {
        add('strict', 'git-branch-D-main', 'force-deleting main/master branch');
      }
      break;
    case 'stash':
      if (rest[0] === 'clear') add('strict', 'git-stash-clear', 'git stash clear drops all stashes');
      break;
    case 'reflog':
      if (rest[0] === 'expire') add('strict', 'git-reflog-expire', 'git reflog expire removes recovery points');
      break;
  }
}

// Skip leading global options; returns the index of the first non-option word.
function skipOptions(args, longValue, shortValue) {
  let i = 0;
  while (i < args.length && args[i].startsWith('-') && args[i] !== '-') {
    const a = args[i];
    if (a === '--') { i++; break; }
    if (a.startsWith('--')) {
      i += (a.includes('=') || !longValue.has(a)) ? 1 : 2;
    } else {
      let take = 1;
      for (let k = 1; k < a.length; k++) {
        if (shortValue.includes(a[k])) { take = k === a.length - 1 ? 2 : 1; break; }
      }
      i += take;
    }
  }
  return i;
}

const CONTAINER_VALUE_LONG = new Set(['--context', '--host', '--config', '--log-level', '--tlscacert',
  '--tlscert', '--tlskey', '--connection', '--url', '--identity', '--root', '--runroot', '--storage-driver',
  '--storage-opt', '--cgroup-manager', '--events-backend', '--hooks-dir', '--namespace', '--network-cmd-path',
  '--tmpdir', '--runtime', '--conmon', '--imagestore', '--ssh']);
const COMPOSE_VALUE_LONG = new Set(['--file', '--project-name', '--project-directory', '--env-file', '--profile',
  '--ansi', '--progress', '--parallel', '--context', '--host', '--log-level', '--tlscacert', '--tlscert', '--tlskey']);

function checkContainer(rest, cmd, add) {
  const ops = rest.filter(a => !a.startsWith('-'));
  if (ops[0] === 'volume' && ['rm', 'remove', 'prune'].includes(ops[1])) {
    add('high', 'docker-vol-rm', `${cmd} volume deletion loses data`);
  } else if (['system', 'image', 'container', 'builder', 'buildx', 'network'].includes(ops[0]) && ops[1] === 'prune') {
    if (rest.includes('--volumes')) add('high', 'docker-vol-rm', `${cmd} prune --volumes loses data`);
    else add('strict', 'docker-prune', `${cmd} prune removes unused images, containers, networks or build cache`);
  }
}

function checkCompose(args, cmd, add) {
  const rest = args.slice(skipOptions(args, COMPOSE_VALUE_LONG, 'fpcH'));
  if (rest[0] !== 'down') return;
  const { flags } = splitArgs(rest.slice(1));
  if (flags.includes('--volumes') || hasShort(flags, 'v')) {
    add('high', 'docker-vol-rm', `${cmd} down -v deletes volumes`);
  }
}

function checkSimple(r, seg, ctx, depth, out) {
  const { cmd, args, elevated } = r;
  const add = (level, id, reason) => out.push({ level, id, reason });

  if (SHELL_RE.test(cmd) || OTHER_INTERP_RE.test(cmd) || cmd === 'eval' || cmd === 'source' || cmd === '.') {
    if (SUBST_FETCH_RE.test(seg.raw)) add('high', 'curl-pipe-sh', 'executing downloaded code (RCE risk)');
  }
  if (SHELL_RE.test(cmd)) {
    const ci = args.findIndex(a => /^-[a-zA-Z]*c[a-zA-Z]*$/.test(a));
    if (ci >= 0 && args[ci + 1] != null) analyze(unmaskGlob(args[ci + 1]), ctx, depth + 1, out);
  }
  if (cmd === 'eval') analyze(unmaskGlob(args.join(' ')), ctx, depth + 1, out);

  switch (cmd) {
    case 'rm': {
      const { flags, operands } = splitArgs(args);
      if (flags.includes('--no-preserve-root')) add('critical', 'rm-no-preserve-root', 'rm --no-preserve-root');
      for (const t of operands) {
        const c = classifyPath(t, ctx, 'full');
        if (c) add('critical', c.id, `rm targeting ${c.reason}`);
      }
      if (elevated) add('strict', 'sudo-rm', 'sudo rm has elevated privileges');
      break;
    }
    case 'find': {
      const starts = [];
      for (const a of args) {
        if (a.startsWith('-') || a === '!') break;
        starts.push(a);
      }
      const destructive = args.includes('-delete') ||
        args.some((a, i) => /^-exec(dir)?$/.test(a) && /^(rm|shred|unlink)$/.test(path.basename(args[i + 1] || '')));
      if (destructive) {
        for (const s of starts.length ? starts : ['.']) {
          const c = classifyPath(s, ctx, 'broad');
          if (c) add('high', 'find-delete', `find deleting under ${c.reason}`);
        }
      }
      break;
    }
    case 'dd':
      if (args.some(a => a.startsWith('of=') && DISK_RE.test(a.slice(3)))) {
        add('critical', 'dd-disk', 'dd writing to disk device');
      }
      break;
    case 'wipefs': case 'shred': case 'blkdiscard':
      if (args.some(a => DISK_RE.test(a))) add('critical', 'disk-wipe', `${cmd} on a disk device`);
      break;
    case 'chmod': case 'chown': case 'chgrp': {
      const { flags, operands } = splitArgs(args);
      if (cmd === 'chmod' && /^(0?777|a[+=]rwx|ugo[+=]rwx)$/.test(operands[0] || '')) {
        add('high', 'chmod-777', 'chmod 777 is a security risk');
      }
      if (hasShort(flags, 'R') || flags.includes('--recursive')) {
        for (const t of operands.slice(1)) {
          const c = classifyPath(t, ctx, 'broad');
          if (c) add('high', 'chmod-recursive', `recursive ${cmd} on ${c.reason}`);
        }
      }
      break;
    }
    case 'git':
      checkGit(args, add);
      break;
    case 'docker': case 'podman': {
      const rest = args.slice(skipOptions(args, CONTAINER_VALUE_LONG, 'cHl'));
      if (rest[0] === 'compose') checkCompose(rest.slice(1), cmd, add);
      else checkContainer(rest, cmd, add);
      break;
    }
    case 'docker-compose': case 'podman-compose':
      checkCompose(args, cmd, add);
      break;
    case 'crontab': {
      const { flags } = splitArgs(args);
      if (hasShort(flags, 'r')) add('strict', 'crontab-r', 'removes all cron jobs');
      break;
    }
    default:
      if (cmd.startsWith('mkfs') && args.some(a => DISK_RE.test(a))) add('critical', 'mkfs', 'mkfs formatting disk');
  }
}

function analyze(src, ctx, depth, out) {
  if (depth > MAX_DEPTH) {
    out.push({ level: 'high', id: 'nesting-too-deep', reason: 'command nesting too deep to analyze' });
    return out;
  }
  if (hasForkBomb(src)) {
    out.push({ level: 'critical', id: 'fork-bomb', reason: 'fork bomb detected' });
  }
  const { segments, subs } = parseShell(src);
  for (const s of subs) analyze(s, ctx, depth + 1, out);

  let fetchInPipe = false;
  let prevPiped = false;
  for (const seg of segments) {
    if (!prevPiped) fetchInPipe = false;
    prevPiped = seg.sep === '|';

    checkRedirects(seg.words, (l, id, reason) => out.push({ level: l, id, reason }));
    const r = unwrap(seg.words);
    if (!r) continue;

    if (fetchInPipe) {
      const shellRuns = SHELL_RE.test(r.cmd) && !r.args.some(a => /^-[a-zA-Z]*c[a-zA-Z]*$/.test(a));
      const otherRuns = OTHER_INTERP_RE.test(r.cmd) && (r.args.length === 0 || r.args[0] === '-');
      if (shellRuns || otherRuns) {
        out.push({ level: 'high', id: 'curl-pipe-sh', reason: 'piping URL to interpreter (RCE risk)' });
      }
    }
    if (FETCHERS.has(r.cmd)) fetchInPipe = true;

    checkSimple(r, seg, ctx, depth, out);
  }
  return out;
}

// opts: { cwd, home } - override for tests; defaults to process cwd and $HOME.
function checkCommand(cmd, safetyLevel = SAFETY_LEVEL, opts = {}) {
  const threshold = LEVELS[safetyLevel] ?? LEVELS[DEFAULT_SAFETY_LEVEL];
  const findings = analyze(cmd, makeCtx(opts), 0, [])
    .filter(f => LEVELS[f.level] <= threshold)
    .sort((a, b) => LEVELS[a.level] - LEVELS[b.level]);
  return findings.length
    ? { blocked: true, pattern: findings[0] }
    : { blocked: false, pattern: null };
}

// ------------------------------------------------------------------- main

function respond(decision, reason) {
  console.log(JSON.stringify({
    hookSpecificOutput: { hookEventName: 'PreToolUse', permissionDecision: decision, permissionDecisionReason: reason },
  }));
}

// Hook failure must not silently allow the command.
function failSafe(e) {
  log({ level: 'ERROR', error: e && e.message });
  respond('ask', `[HOOK-ERROR] block-dangerous-commands could not check this command: ${e && e.message}`);
}

async function main() {
  let data;
  try {
    let input = '';
    for await (const chunk of process.stdin) input += chunk;
    data = JSON.parse(input);
  } catch (e) {
    return failSafe(e);
  }

  try {
    const { tool_name, tool_input, session_id, cwd, permission_mode } = data;
    if (tool_name !== 'Bash') return console.log('{}');

    const cmd = tool_input?.command || '';
    const result = checkCommand(cmd, SAFETY_LEVEL, { cwd });
    if (!result.blocked) return console.log('{}');

    const p = result.pattern;
    const shouldAsk = ASK[p.level] === true;
    const decision = shouldAsk ? 'ask' : 'deny';
    log({ level: shouldAsk ? 'ASK' : 'BLOCKED', id: p.id, priority: p.level, decision, cmd: redact(cmd), session_id, cwd, permission_mode });
    respond(decision, `[${TAGS[p.level]}] [${p.id}] ${p.reason}`);
  } catch (e) {
    failSafe(e);
  }
}

if (require.main === module) {
  main();
} else {
  module.exports = { LEVELS, SAFETY_LEVEL, ASK, checkCommand, parseShell, redact };
}
