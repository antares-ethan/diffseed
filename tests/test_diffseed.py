"""End-to-end checks through the standalone DiffSeed CLI."""
import json
import os
from pathlib import Path
from subprocess import run
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "skills/diffseed/scripts/diffseed.py"


class DiffSeed(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.out = self.base / "result"

    def invoke(self, *args, fail=False):
        p = run([sys.executable, str(APP), *map(str,args), "--out",str(self.out)],
                cwd=self.base, capture_output=True, text=True, timeout=35)
        if fail:
            self.assertEqual(p.returncode,2,p.stderr)
            self.assertNotIn("Traceback",p.stderr)
            return p.stderr
        self.assertEqual(p.returncode,0,p.stderr)
        return json.loads((self.out/"report.json").read_text())

    def test_breakpoint_is_shrunk_and_test_separates_the_two_versions(self):
        report = self.invoke("demo","--lang","zh")
        self.assertEqual(report["summary"]["changed"],1)
        self.assertEqual(report["witness"]["input"],{"width":768})
        self.assertEqual(report["witness"]["before"],{"value":2})
        self.assertEqual(report["witness"]["after"],{"value":1})
        self.assertTrue((self.out/"index.html").exists())
        test = self.out/"regression.test.mjs"
        red=run(["node","--test",str(test)],cwd=self.base,capture_output=True)
        green=run(["node","--test",str(test)],cwd=self.base,capture_output=True,
                  env=dict(os.environ,DIFFSEED_MODULE=str(APP.parents[1]/"assets/old.mjs")))
        self.assertEqual(red.returncode,1)
        self.assertIn(b"expected",red.stdout.lower())
        self.assertEqual(green.returncode,0,green.stdout)

    def pair(self, old, new, cases, ext=".py", options=()):
        a,b,path=(self.base/("old"+ext), self.base/("new"+ext), self.base/"cases.json")
        a.write_text(old);b.write_text(new);path.write_text(json.dumps(cases))
        return self.invoke("compare",a,b,"--fn","f","--cases",path,*options)

    def test_stable_equal_values_yield_no_failure_or_test(self):
        f="def f(arg): return [arg, True]"
        report=self.pair(f,f,[0,False,None,{"part":"x"},[1,2]])
        self.assertEqual(report["summary"]["same"],5)
        self.assertIsNone(report["witness"])
        self.assertFalse((self.out/"test_regression.py").exists())

    def test_python_nested_path_and_strict_bool_comparison(self):
        report=self.pair("def f(q): return {'items':[{'ok':True}]}",
                         "def f(q): return {'items':[{'ok':1}]}",
                         [{"a":[1,2,3],"required":9}],options=("--keep","required"))
        self.assertEqual(report["witness"]["field"],'$["items"][0]["ok"]')
        self.assertIn("required",report["witness"]["input"])
        self.assertNotEqual(run([sys.executable,str(self.out/"test_regression.py")],capture_output=True).returncode,0)
        check=run([sys.executable,str(self.out/"test_regression.py")],capture_output=True,
                  env=dict(os.environ, DIFFSEED_MODULE=str(self.base/"old.py")))
        self.assertEqual(check.returncode,0,check.stderr)

    def test_stateful_answers_are_unstable(self):
        counter="n=0\ndef f(x):\n global n\n n+=1\n return n"
        report=self.pair("def f(x): return 0",counter,[10,11])
        self.assertEqual(report["summary"]["unstable"],2)
        self.assertIsNone(report["witness"])

    def test_error_and_unknown_are_never_counted_as_equal(self):
        report=self.pair("def f(x): return 4//x","def f(x): return 1//(x-1)",[0,1])
        self.assertEqual(report["summary"]["unscored"],1)
        self.assertEqual(report["witness"]["after"],{"error":"ZeroDivisionError"})

    def test_mixed_content_is_inert_in_report(self):
        text="</script><script>console.log('oops')</script>"
        report=self.pair("def f(x): return x","def f(x): return None",[text])
        self.assertNotIn(text,(self.out/"index.html").read_text())
        self.assertEqual(report["witness"]["input"],text)

    def test_typescript_async_and_neighbor_generation(self):
        report=self.pair("export async function f(x:number) {return x>=10}",
                         "export async function f(x:number) {return x>10}",[9],".mts",("--neighbors",))
        self.assertEqual(report["witness"]["input"],10)
        self.assertEqual(report["summary"]["same"],2)

    def test_node_undefined_is_unscored_instead_of_silently_dropped(self):
        report=self.pair("exports.f=x=>({a:x})","exports.f=x=>({a:x, b:undefined})",[1],".cjs")
        self.assertEqual(report["summary"]["unscored"],1)
        self.assertIsNone(report["witness"])

    def test_malformed_case_file_does_not_run_functions(self):
        path=self.base/"bad.json"
        path.write_text('[{"a":1,"a":2}]')
        error=self.invoke("compare","missing.py","missing2.py","--fn","missing","--cases",path,fail=True)
        self.assertIn("Duplicate",error)
        self.assertFalse(self.out.exists())

    def test_input_failure_is_not_an_output_overwrite(self):
        self.out.mkdir()
        (self.out/"index.html").write_text("keep me")
        self.invoke("demo",fail=True)
        self.assertEqual((self.out/"index.html").read_text(),"keep me")

    def test_bounds_on_oracle_execution(self):
        a=self.base/"wait.py"
        a.write_text("import time\ndef f(x): time.sleep(2)")
        cases=self.base/"case.json"
        cases.write_text("[1]")
        self.assertIn("exceeded",self.invoke("compare",a,a,"--fn","f","--cases",cases,
                                            "--timeout","0.1",fail=True))
        self.assertFalse(self.out.exists())

    def test_regression_observes_json_for_dictionary_objects(self):
        report=self.pair("export function f(x){ return Object.assign(Object.create(null), {a:-0}); }",
                         "export function f(x){ return {a:1}; }",[11],".mjs")
        self.assertEqual(report["witness"]["before"],{"value":{"a":0}})
        test=self.out/"regression.test.mjs"
        red=run(["node","--test",str(test)],cwd=self.base,capture_output=True)
        green=run(["node","--test",str(test)],cwd=self.base,capture_output=True,
                  env=dict(os.environ, DIFFSEED_MODULE=str(self.base/"old.mjs")))
        self.assertEqual(red.returncode,1)
        self.assertEqual(green.returncode,0,green.stdout)

    def test_sanitized_pagination_full_page_boundary_and_constraint(self):
        folder=ROOT/"examples"
        report=self.invoke("compare",folder/"previous.py",folder/"refactor.py","--cases",folder/"cases.json",
                           "--fn","page_count","--keep","page_size","--keep","item_count","--sweep","item_count=0:31")
        self.assertEqual(report["summary"],{"same":35,"changed":7,"unscored":0,"unstable":0})
        self.assertEqual(report["witness"]["input"],{"item_count":1,"page_size":1})
        self.assertEqual(report["witness"]["field"],'$["pages"]')
        self.assertEqual([r["sample"] for r in report["cases"] if r["sample"] is not None and r["status"]=="changed"],[10,20,30])

    def test_regression_paths_cross_windows_drives(self):
        from pathlib import PureWindowsPath
        from types import SimpleNamespace
        from skills.diffseed.scripts.diffseed import regression
        out = SimpleNamespace(resolve=lambda: PureWindowsPath("C:/runs/result"))
        witness = {"input": {"n": 4}, "before": {"value": 1}}
        for ext in ("mjs", "py"):
            with self.subTest(ext=ext):
                args = SimpleNamespace(new=PureWindowsPath("D:/repo with spaces/new."+ext),
                                       new_fn="probe", out=out)
                _,code = regression(args, witness)
                self.assertIn('"D:/repo with spaces/new.'+ext+'"',code)
                self.assertIn("DIFFSEED_MODULE",code)
