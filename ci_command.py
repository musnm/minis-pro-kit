#!/usr/bin/env python3
"""Stream build output and retain bounded failure diagnostics."""
import collections
import os
import pathlib
import queue
import re
import signal
import subprocess
import sys
import threading
import time

command = sys.argv[1:]
if not command:
    raise SystemExit('A build command is required')
is_ffmpeg = './deps/build_ffmpeg.sh' in ' '.join(command)
if is_ffmpeg:
    source = pathlib.Path('app/deps/build_ffmpeg.sh')
    text = source.read_text()
    old = 'curl -fL# "$url" -o "$tmp/$tarball"'
    new = 'curl -fL --retry 3 --retry-delay 3 --connect-timeout 20 --max-time 180 --speed-limit 1024 --speed-time 30 "$url" -o "$tmp/$tarball"'
    assert text.count(old) == 1, 'Expected one FFmpeg source download'
    source.write_text(text.replace(old, new, 1))
errors = collections.deque(maxlen=160)
tail = collections.deque(maxlen=30)
path = pathlib.Path(os.environ['RUNNER_TEMP']) / ('build-step-' + os.environ.get('GITHUB_ACTION', 'command') + '.log')
lines = queue.Queue()
started = time.monotonic()
limit = 1200 if is_ffmpeg else 3600
with path.open('w') as log:
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors='replace', bufsize=1, start_new_session=True)
    def read_output():
        for line in process.stdout:
            lines.put(line)
        lines.put(None)
    threading.Thread(target=read_output, daemon=True).start()
    last_notice = started
    timed_out = False
    while True:
        now = time.monotonic()
        if now - started > limit:
            timed_out = True
            os.killpg(process.pid, signal.SIGTERM)
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
            errors.append('error: Build command exceeded ' + str(limit) + ' seconds')
            break
        try:
            line = lines.get(timeout=1)
        except queue.Empty:
            if now - last_notice >= 60:
                print('[build heartbeat] elapsed=' + str(int(now - started)) + 's; last output=' + (tail[-1] if tail else '(none)'), flush=True)
                last_notice = now
            continue
        if line is None:
            break
        print(line, end='', flush=True)
        log.write(line)
        log.flush()
        tail.append(line.rstrip()[:1500])
        if re.search(r'error:|fatal:|FAILED:|CMake Error|ERROR:|not found|No such file', line, re.I):
            errors.append(line.rstrip()[:2000])
    status = 124 if timed_out else process.wait()
if status:
    for title, entries in [('Build errors', errors), ('Build log tail', tail)]:
        chunk = []
        size = 0
        for line in entries:
            if chunk and size + len(line) > 3000:
                message = '\n'.join(chunk).replace('%', '%25').replace('\r', '%0D').replace('\n', '%0A')
                print('::error title=' + title + '::' + message, flush=True)
                chunk, size = [], 0
            chunk.append(line)
            size += len(line) + 1
        if chunk:
            message = '\n'.join(chunk).replace('%', '%25').replace('\r', '%0D').replace('\n', '%0A')
            print('::error title=' + title + '::' + message, flush=True)
raise SystemExit(status)
