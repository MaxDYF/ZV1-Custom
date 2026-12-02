"""One bounded diagnostic in an observed tmpfs; no color or memory-write backend."""
import hashlib
from io import BytesIO
import json
from pathlib import Path
import re
import secrets
import time
from .devprobe import run_session, set_terminal


def exchange(camera, shell, tag, transcript, *, seconds=15, limit=32768, strip_body=True, raw_body=False):
    begin, end = 'ZVBEGIN_' + tag, 'ZVEND_' + tag
    request = f"printf '\\n{begin}\\n'; {shell}; zvdev_rc=$?; printf '\\n{end}:%d\\n' \"$zvdev_rc\"\n"
    if len(request.encode('ascii')) > 2048:
        raise ValueError('Terminal command exceeds line bound')
    camera.dev.writeTerminal(request.encode('ascii'))
    raw = bytearray()
    deadline = time.monotonic() + seconds
    try:
        while time.monotonic() < deadline:
            block = camera.dev.readTerminal()
            if len(raw) + len(block) > limit:
                raise ValueError('Step output exceeds bound')
            raw.extend(block)
            # Never accept a partially received status (e.g. :0 before 1\n).
            # Discard only the uncompleted final line for this iteration.
            lines = raw.decode('ascii', 'replace').replace('\r', '').split('\n')[:-1]
            endings = [(i, line) for i, line in enumerate(lines) if re.fullmatch(end + r':\d+', line)]
            if endings:
                starts = [i for i, line in enumerate(lines) if line == begin]
                if len(starts) != 1 or len(endings) != 1 or starts[0] >= endings[0][0]:
                    raise ValueError('Ambiguous step framing')
                status = int(endings[0][1].split(':')[1])
                body = '\n'.join(lines[starts[0]+1:endings[0][0]])
                if strip_body:
                    body = body.strip()
                if status:
                    raise RuntimeError(f'Step {tag} failed ({status}): {body}')
                if raw_body:
                    pattern = (rb'(?:^|\r?\n)' + begin.encode('ascii') + rb'\r?\n(.*?)\r?\n'
                               + end.encode('ascii') + rb':0\r?\n')
                    matches = re.findall(pattern, bytes(raw), flags=re.DOTALL)
                    if len(matches) != 1:
                        raise ValueError('Ambiguous raw step payload')
                    return matches[0]
                return body
        raise TimeoutError('Step deadline exceeded: ' + tag)
    finally:
        transcript.extend(raw)

