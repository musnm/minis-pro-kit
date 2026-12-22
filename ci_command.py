#!/usr/bin/env python3
"""Stream a CI command and retain its failure diagnostics."""
import collections
import os
import pathlib
import re
import subprocess
import sys

command = sys.argv[1:]
if not command:
    raise SystemExit('A build command is required')
errors = collections.deque(maxlen=24)
tail = collections.deque(maxlen=35)
path = pathlib.Path(os.environ['RUNNER_TEMP']) / ('build-step-' + os.environ.get('GITHUB_ACTION', 'command') + '.log')
with path.open('w') as log:
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors='replace', bufsize=1)
    for line in process.stdout:
        print(line, end='', flush=True)
        log.write(line)
        tail.append(line.rstrip())
        if re.search(r'error:|fatal:|FAILED:|CMake Error|ERROR:|not found|No such file', line, re.I):
            errors.append(line.rstrip())
    status = process.wait()
if status:
    for title, lines in [('Build errors', errors), ('Build log tail', tail)]:
        message = '\n'.join(lines)[-14000:]
        message = message.replace('%', '%25').replace('\r', '%0D').replace('\n', '%0A')
        print('::error title=' + title + '::' + message, flush=True)
raise SystemExit(status)
