"""Adapter for one-argument Python functions in local, trusted source files."""
import asyncio
import contextlib
import importlib.util
import inspect
import io
import json
import math
from pathlib import Path
import sys


def supported(value):
    if value is None or type(value) in (str, bool):
        return True
    if isinstance(value, int):
        return abs(value) <= 9007199254740991
    if isinstance(value, float):
        return math.isfinite(value)
    if type(value) is list:
        return all(supported(x) for x in value)
    return type(value) is dict and all(type(k) is str and supported(v) for k,v in value.items())


async def collect():
    inputs = json.loads(sys.stdin.buffer.read())
    file, name = sys.argv[1:]
    # Load siblings from the same trusted local module tree.
    sys.path.insert(0, str(Path(file).resolve().parent))
    spec = importlib.util.spec_from_file_location("_subject", file)
    subject = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = subject
    spec.loader.exec_module(subject)
    fn = getattr(subject, name, None)
    if not callable(fn):
        raise ValueError("Missing named function " + name)
    results = []
    for item in inputs:
        try:
            result = fn(item)
            if inspect.isawaitable(result):
                result = await result
        except Exception as exc:
            results.append({"error": type(exc).__name__})
            continue
        try:
            if not supported(result):
                raise ValueError()
            encoded = json.dumps(result, allow_nan=False)
            if len(encoded) > 32768:
                raise ValueError()
            results.append({"value": json.loads(encoded)})
        except (ValueError, TypeError, RecursionError):
            results.append({"unsupported": True})
    return results


with contextlib.redirect_stdout(io.StringIO()):
    observations = asyncio.run(collect())
print(json.dumps(observations))
