#!/usr/bin/env python3
"""DiffSeed compares trusted local functions on the same JSON inputs."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import copy
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ASSETS = HERE.parent / "assets"
JS = {".js", ".mjs", ".cjs", ".ts", ".mts", ".cts"}
LIMIT = 256


def encode(value):
    return json.dumps(value, allow_nan=False, sort_keys=True, separators=(",", ":"))


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate input key.")
    return obj


def check_numbers(value):
    if isinstance(value, (int, float)) and abs(value) > 9007199254740991:
        raise ValueError("Inputs exceed the portable numeric range.")
    if isinstance(value, (list,dict)):
        for item in value if isinstance(value,list) else value.values():
            check_numbers(item)


def cases(path, sweep, neighbors):
    if not path.is_file() or path.stat().st_size > 512 * 1024:
        raise ValueError("Use a local JSON file up to 512 KiB.")
    values = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
    if not isinstance(values,list) or not 1 <= len(values) <= LIMIT:
        raise ValueError("Expected a JSON array of 1 to 256 one-argument inputs.")
    rows = {}

    def add(value, origin, sample=None):
        check_numbers(value)
        key = encode(value)
        if len(key) > 32768:
            raise ValueError("Keep every input under 32 KiB of encoded JSON.")
        rows.setdefault(key, {"input":value, "origin":origin, "sample":sample})
        if len(rows) > LIMIT:
            raise ValueError("Too many distinct cases. Narrow the sweep to stay within 256.")

    for value in values:
        add(value,"seed")
    axis = None
    if sweep:
        m = re.fullmatch(r"([\w-]+|\$)=(-?\d+):(-?\d+)",sweep)
        if not m:
            raise ValueError("Expected --sweep width=760:776 or --sweep '$=0:10'.")
        axis, start, stop = m[1], int(m[2]), int(m[3])
        first = values[0]
        if stop < start or stop-start >= LIMIT:
            raise ValueError("Use an inclusive ascending range up to 256 values.")
        if axis != "$" and (not isinstance(first,dict) or axis not in first):
            raise ValueError("The sweep field must exist on the first input.")
        for point in range(start,stop+1):
            value = point if axis=="$" else {**first,axis:point}
            add(value,"sweep",point)
            rows[encode(value)]["sample"]=point
    if neighbors:
        for v in values:
            pairs = list(v.items()) if isinstance(v,dict) else [(None,v)]
            for key,n in pairs:
                if type(n) is int:
                    for probe in (n-1,n+1):
                        add(probe if key is None else {**v,key:probe},"neighbor")
    return list(rows.values()),axis


def execute(module, name, values, timeout):
    suffix = module.suffix.lower()
    if not module.is_file() or suffix not in JS|{".py"}:
        raise ValueError("Choose a local JS, erasable TypeScript or Python source file.")
    if suffix == ".py":
        cmd = [sys.executable,"-B",str(HERE/"worker.py")]
    else:
        cmd = ["node",str(HERE/"worker.mjs")]
    # Deliberately pass argv without a shell. This isolates module state, not system access.
    try:
        proc = subprocess.run([*cmd,str(module),name],input=encode(values).encode(),
                              cwd=module.parent,capture_output=True,timeout=timeout)
    except subprocess.TimeoutExpired:
        raise ValueError(f"{module.name} exceeded {timeout:g}s per batch.") from None
    if proc.returncode:
        msg = proc.stderr.decode("utf-8","replace").splitlines()
        detail = next((line for line in reversed(msg) if "Error:" in line), "Check imports and function name.")
        raise ValueError(f"Could not load {module.name}. {detail[:240]}")
    try:
        results = json.loads(proc.stdout)
        if not isinstance(results,list) or len(results)!=len(values):
            raise ValueError()
        return results
    except ValueError:
        raise ValueError(f"{module.name} produced an invalid result stream. Remove direct stdout writes.") from None


def evaluate(args, values):
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = [pool.submit(execute,path,fn,values,args.timeout)
                for path,fn in ((args.old,args.fn),(args.new,args.new_fn))]
        return list(zip(*(job.result() for job in jobs)))


def changed_field(a,b,path="$"):
    if type(a) is not type(b):
        return path
    if isinstance(a,dict):
        for k in sorted(set(a) | set(b)):
            new_path=path+"["+json.dumps(k,ensure_ascii=False)+"]"
            if k not in a or k not in b:
                return new_path
            if encode(a[k])!=encode(b[k]):
                return changed_field(a[k],b[k],new_path)
    if isinstance(a,list):
        for i in range(max(len(a),len(b))):
            if i>=len(a) or i>=len(b) or encode(a[i])!=encode(b[i]):
                return changed_field(a[i],b[i],f"{path}[{i}]") if i<min(len(a),len(b)) else f"{path}[{i}]"
    return path


def smaller(value, keep=()):
    """A deterministic set of deletion and numeric reductions, in large-to-small chunks."""
    if isinstance(value,(dict,list,str)):
        keys = list(value) if isinstance(value,dict) else range(len(value))
        if not keys:
            return
        size = len(keys)
        while size:
            for i in range(0,len(keys),size):
                if isinstance(value,dict):
                    deleted=set(keys[i:i+size])-set(keep)
                    if deleted:
                        yield {k:v for k,v in value.items() if k not in deleted}
                else:
                    yield value[:i]+value[i+size:]
            size //= 2
        if not isinstance(value,str):
            for key in keys:
                for v in smaller(value[key]):
                    replacement=copy.copy(value)
                    replacement[key]=v
                    yield replacement
    elif type(value) in (int,float) and value:
        magnitude=abs(value)
        sign=1 if value>0 else -1
        yield 0
        if magnitude>1:
            yield sign
        step=int(magnitude/2)
        while step:
            yield value-sign*step
            step //= 2
    elif value is True:
        yield False


def reduce_case(args, row):
    current = row["input"]
    original = (row["before"],row["after"])
    attempts = 0
    seen = {encode(current)}
    steps = [current]
    while attempts < args.budget:
        probes=[]
        for probe in smaller(current,args.keep):
            key=encode(probe)
            if key not in seen:
                probes.append(probe)
                seen.add(key)
            if len(probes)>=min(12,args.budget-attempts):
                break
        if not probes:
            break
        attempts+=len(probes)
        observations=evaluate(args,probes)
        valid=[probe for probe,result in zip(probes,observations)
               if encode(result)==encode(original)]
        if valid:
            current=min(valid,key=lambda x:len(encode(x)))
            steps.append(current)
        # If a batch has no successful reductions, continue past its seen probes.
    # Verify each side with a single input in a fresh interpreter.
    for candidate in reversed(steps):
        if encode(evaluate(args,[candidate])[0])==encode(original):
            return dict(input=candidate,initial=row["input"],before=row["before"],after=row["after"],
                        field=row["field"],attempts=attempts,steps=steps[:next(i for i,s in enumerate(steps) if encode(s)==encode(candidate))+1])
    return None


def compare(args):
    if not 0 <= args.budget <= 256 or not 0.01 <= args.timeout <= 60:
        raise ValueError("Use --budget 0..256 and a timeout in (0, 60].")
    args.old,args.new=args.old.resolve(),args.new.resolve()
    args.new_fn=args.new_fn or args.fn
    rows,axis=cases(args.cases,args.sweep,args.neighbors)
    values=[r["input"] for r in rows]
    first=evaluate(args,values)
    second=evaluate(args,values[::-1])[::-1]
    for row,pair,again in zip(rows,first,second):
        a,b=pair
        row.update(before=a,after=b)
        if encode(pair)!=encode(again):
            row["status"]="unstable"
        elif "value" not in a or "unsupported" in b:
            row["status"]="unscored"
        elif encode(a)!=encode(b):
            row["status"]="changed"
            row["field"]=changed_field(a["value"],b["value"]) if "value" in b else "$"
        else:
            row["status"]="same"
    witness=None
    for row in rows:
        if row["status"]=="changed":
            witness=reduce_case(args,row)
            if witness:
                break
            row["status"]="unstable"
    summary={k:sum(r["status"]==k for r in rows) for k in ("same","changed","unstable","unscored")}
    return dict(lang=args.lang,summary=summary,cases=rows,axis=axis,witness=witness,demo=args.action=="demo",
                old=args.old.name,new=args.new.name,fn=args.new_fn)


def regression(args,w):
    out = args.out.resolve()
    if args.new.drive.casefold() != out.drive.casefold():
        # Windows cannot express a relative path across drives or network shares.
        path = args.new.as_posix()
    else:
        path = os.path.relpath(args.new, out).replace(os.sep, "/")
        if not path.startswith((".", "/")):
            path = "./" + path
    sample=encode(encode(w["input"]))
    expected=encode(encode(w["before"]["value"]))
    if args.new.suffix.lower() in JS:
        return "regression.test.mjs",f"""// Observed baseline. Approve the expected behavior before adopting this test.
import test from 'node:test';
import assert from 'node:assert/strict';
import {{fileURLToPath,pathToFileURL}} from 'node:url';
import {{resolve,dirname}} from 'node:path';

const file = process.env.DIFFSEED_MODULE || resolve(dirname(fileURLToPath(import.meta.url)),{encode(path)});
const subject = await import(pathToFileURL(file).href);
const name = {encode(args.new_fn)};
const fn = subject[name] ?? subject.default?.[name];
test('preserve observed behavior', async () => {{
  const result = await fn(JSON.parse({sample}));
  // Compare the same JSON representation used by the two observation workers.
  const observed = JSON.parse(JSON.stringify(result));
  assert.deepStrictEqual(observed, JSON.parse({expected}));
}});
"""
    return "test_regression.py",f'''"""Observed baseline. Review the expected behavior before adopting this test."""
import asyncio
import importlib.util
import inspect
import json
import os
from pathlib import Path
import sys
import unittest

filename = Path(os.environ.get("DIFFSEED_MODULE", Path(__file__).resolve().parent / {encode(path)})).resolve()
sys.path.insert(0, str(filename.parent))
spec = importlib.util.spec_from_file_location("_subject", filename)
subject = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = subject
spec.loader.exec_module(subject)


class Regression(unittest.TestCase):
    def test_observed_behavior(self):
        value = getattr(subject, {encode(args.new_fn)})(json.loads({sample}))
        if inspect.isawaitable(value):
            value = asyncio.run(value)
        expected = json.loads({expected})
        self.assertEqual(json.dumps(value, sort_keys=True), json.dumps(expected, sort_keys=True))


if __name__ == "__main__":
    unittest.main()
'''


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--version",action="version",version="0.1.0")
    modes=cli.add_subparsers(dest="action",required=True)
    for action in ("demo","compare"):
        sub=modes.add_parser(action)
        sub.add_argument("--out",type=Path,required=True,help="New local output directory")
        sub.add_argument("--lang",choices=("en","zh"),default="en")
        sub.add_argument("--timeout",type=float,default=5,help="Per-batch timeout in seconds")
        sub.add_argument("--budget",type=int,default=96,help="Maximum reduction probes")
        sub.add_argument("--keep",action="append",default=[],help="Preserve this top-level key while reducing")
        if action=="demo":
            sub.set_defaults(old=ASSETS/"old.mjs",new=ASSETS/"new.mjs",fn="columns",new_fn=None,
                             cases=ASSETS/"inputs.json",sweep="width=760:776",neighbors=False)
        else:
            sub.add_argument("old",type=Path)
            sub.add_argument("new",type=Path)
            sub.add_argument("--fn",required=True,help="Named export or top-level Python function")
            sub.add_argument("--new-fn",help="Override the candidate function name")
            sub.add_argument("--cases",required=True,type=Path,help="JSON array of arguments")
            sub.add_argument("--sweep",help="Integers, e.g. width=750:780 on the first sample")
            sub.add_argument("--neighbors",action="store_true",help="Include adjacent integers")
    args=cli.parse_args()
    if args.out.exists() or args.out.is_symlink():
        cli.error("Output exists. Choose a new directory.")
    result=compare(args)
    page=(ASSETS/"report.html").read_text(encoding="utf-8")
    page=page.replace("@@DATA@@",encode(result).replace("<","\\u003c"))
    files={"report.json":json.dumps(result,indent=2,ensure_ascii=True)+"\n","index.html":page}
    if result["witness"]:
        name,code=regression(args,result["witness"])
        files[name]=code
        files["witness.json"]=json.dumps([result["witness"]["input"]],indent=2)+"\n"
    args.out.mkdir(parents=True,mode=0o700)
    try:
        for name,content in files.items():
            (args.out/name).write_text(content,encoding="utf-8")
    except OSError:
        shutil.rmtree(args.out,ignore_errors=True)
        raise
    print(json.dumps(dict(summary=result["summary"],output=str(args.out),files=list(files))))


if __name__=="__main__":
    try:
        main()
    except (OSError, ValueError, RecursionError) as error:
        print(f"diffseed: {error}",file=sys.stderr)
        sys.exit(2)
