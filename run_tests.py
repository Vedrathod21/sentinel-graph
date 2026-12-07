import unittest, json, sys, time
sys.path.insert(0, ".")
class R(unittest.TextTestResult):
    def __init__(s, *a, **k):
        super().__init__(*a, **k); s.rows = []
    def _add(s, t, status):
        doc = (t.shortDescription() or t.id()).strip()
        tc, _, name = doc.partition(" ")
        s.rows.append(dict(id=tc, name=name, status=status))
    def addSuccess(s, t): super().addSuccess(t); s._add(t, "PASS")
    def addFailure(s, t, e): super().addFailure(t, e); s._add(t, "FAIL")
    def addError(s, t, e): super().addError(t, e); s._add(t, "ERROR")
suite = unittest.defaultTestLoader.discover("tests")
t = time.time()
res = unittest.TextTestRunner(resultclass=R, verbosity=1).run(suite)
rows = sorted(res.rows, key=lambda r: r["id"])
json.dump(dict(tests=rows, total=len(rows), passed=sum(r["status"] == "PASS" for r in rows), seconds=round(time.time() - t, 1)), open("out/test_results.json", "w"), indent=1)
print(len(rows), "tests,", sum(r["status"] == "PASS" for r in rows), "passed")
sys.exit(0 if res.wasSuccessful() else 1)
