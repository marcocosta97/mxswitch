"""Shared black-box CLI contracts. Run python3 tests/test_cli.py python bash.
All mismatches fail. --strict also rejects unexpected stderr on success.
"""
import argparse
import json
import os
import re
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
DATA = json.loads((HERE / 'fixtures/cli.json').read_text())


def replies(case):
    # Keyed by slot, feature index, function and first two parameter bytes.
    # The transport echoes each request header, including its software ID.
    for slot, device in enumerate(DATA['slots'], 1):
        name = b'' if case.get('unnamed') and slot == 1 else device['name'].encode()
        payloads = {
            '0_0_24_20': b'\x0a', '0_0_0_5': b'\x05', '0_0_0_3': b'\x03',
            '5_0_0_0': bytes([len(name)]), '5_1_0_0': name,
            '3_0_0_0': bytes([2, 0, 0, 0, slot]),
            '3_1_0_0': b'\x01', '3_1_1_0': bytes.fromhex('00524d501234abcd'),
            '0_0_16_4': b'\x06', '6_1_0_0': bytes([88, 80, 1]),
        }
        if not case.get('noHost'):
            payloads['10_0_0_0'] = bytes([3, device['channel'] - 1])
        for key, payload in payloads.items():
            yield f'MX_{slot}_{key}', payload.hex().ljust(32, '0')


def ps_options(args):
    options = {}
    tokens = iter(args)
    for token in tokens:
        if token.isdigit():
            options['Channel'] = int(token)
        elif token == '--name':
            options.setdefault('Name', []).append(next(tokens))
        else:
            options[token.replace('-', '')] = True
    return json.dumps(options)


def command(port, tmp):
    if port == 'c':
        exe = tmp / 'cli_c'
        subprocess.run(['cc', '-Wall', '-Wextra', '-Wno-unused-function',
                        HERE / 'cli_c.c', '-o', exe, '-framework', 'IOKit',
                        '-framework', 'CoreFoundation', '-framework', 'CoreGraphics'], check=True)
        return [exe]
    if port == 'python':
        return [sys.executable, HERE / 'cli_python.py']
    if port == 'bash':
        return ['bash', HERE / 'cli_bash.sh']
    return [port, '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass',
            '-File', HERE / 'cli_powershell.ps1']


# Temporary baseline for the unfixed CLI. Match the observed effects as well
# as the exit status. Unexpected passes require removal of the exception.
KNOWN = {
    'unnamed-slot': {'python', 'bash', 'c', 'pwsh', 'powershell'},
    'unnamed-config': {'python', 'bash', 'c', 'pwsh', 'powershell'},
    'literal-config': {'pwsh', 'powershell'},
    'directory-config': {'bash'},
}


def matches_baseline(port, case_id, result, writes, opened):
    if case_id == 'directory-config':
        diagnostic = (r'[^\n]+/mxswitch\.sh: line \d+: read: read error: 0: Is a directory\n'
                      r'[^\n]+/mxswitch\.sh: line \d+: line: unbound variable\n')
        return (result.returncode == 1 and not opened and not writes and not result.stdout
                and re.fullmatch(diagnostic, result.stderr) is not None)

    # Unnamed slots match their display label. PowerShell also ignores the
    # literal settings[1] config, selecting the mouse instead of the keyboard.
    slots = {'unnamed-slot': [1], 'unnamed-config': [2, 1], 'literal-config': [2]}[case_id]
    names = {1: 'Receiver (slot 1)' if port in ('python', 'bash') else 'receiver (slot 1)',
             2: 'MX Master'}
    lines = [] if port == 'bash' else ['Switching to channel 3 ...']
    lines.extend(f'  {names[slot]}: command sent' for slot in slots)
    return (opened and result.returncode == 0 and not result.stderr
            and writes == [f'{slot}:2' for slot in slots]
            and result.stdout.splitlines() == lines)


def run(port, cmd, case, tmp, strict, expect_known):
    tmp.mkdir()
    cfg = tmp / case.get('filename', 'config')
    log, opened = tmp / 'writes', tmp / 'opened'
    if case.get('directory'):
        cfg.mkdir()
    elif case.get('config', '') is not None:
        cfg.write_bytes(case.get('config', '').encode())
    env = {k: v for k, v in os.environ.items() if not k.startswith('MX_')}
    env.update(replies(case))
    env.update(MX_FAIL=case.get('fail', '-'), LOCALAPPDATA=str(tmp),
               MX_LOG=str(log), MX_CONFIG=str(cfg), MX_OPEN=str(opened))
    args = case['args']
    if port == "bash":
        env["LC_ALL"] = "C"
    ps = port in ('pwsh', 'powershell')
    if ps:
        env['MX_OPTIONS'] = ps_options(args)
        args = []
    else:
        args = ['--config', str(cfg)] + args
    result = subprocess.run(cmd + args, cwd=tmp, env=env, capture_output=True,
                            text=True, timeout=20)
    if port == 'bash':
        # Bash versions place the descriptor on opposite sides of "read error".
        result.stderr = result.stderr.replace(': read: 0: read error:', ': read: read error: 0:')
    writes = log.read_text().splitlines() if log.exists() else []
    expected = case.get('writes', [])
    if ps:
        # Invoke-Switch retries rejected writes four times on Windows.
        expected = [w for w in expected for _ in range(4 if w[0] in env['MX_FAIL'] else 1)]
    out = result.stdout.strip()
    try:
        report = json.loads(out) if 'json' in case else None
    except ValueError:
        report = None
    known = expect_known and port in KNOWN.get(case['id'], set())
    if (result.returncode != case['exit'] or writes != expected
            or (case['exit'] == 2 and (opened.exists() or not result.stderr))
            or case.get('error', '').lower() not in result.stderr.lower()
            or ('stdout' in case and out != case['stdout'])
            or (strict and result.returncode == 0 and result.stderr)
            or report != case.get('json')):
        if known and matches_baseline(port, case['id'], result, writes, opened.exists()):
            return 'XFAIL'
        print(f"{case['id']}: exit={result.returncode}, writes={writes}, "
              f"stdout={out!r}, stderr={result.stderr!r}")
        return 'FAIL'
    return 'XPASS' if known else 'PASS'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('ports', nargs='+', choices=['python', 'bash', 'c', 'pwsh', 'powershell'])
    parser.add_argument('--strict', action='store_true')
    parser.add_argument('--expect-known', action='store_true',
                        help='verify the exact known failures on the unfixed baseline')
    args = parser.parse_args()
    if args.expect_known and not KNOWN.keys() <= {c['id'] for c in DATA['cases']}:
        parser.error('Missing regression scenario')
    if not DATA['cases']:
        parser.error('No CLI scenarios found')
    failed = False
    for port in args.ports:
        with tempfile.TemporaryDirectory() as folder:
            tmp = Path(folder)
            cmd = command(port, tmp)
            passed = 0
            for case in DATA['cases']:
                status = run(port, cmd, case, tmp / case['id'], args.strict, args.expect_known)
                if status == 'PASS':
                    passed += 1
                else:
                    print(port, status, case['id'])
                    if status != 'XFAIL':
                        failed = True
            print(f"{port}: {passed}/{len(DATA['cases'])} passed")
    return int(failed)


if __name__ == '__main__':
    sys.exit(main())
