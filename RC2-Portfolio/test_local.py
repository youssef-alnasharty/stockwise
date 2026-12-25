import launch, unittest, tempfile
from pathlib import Path

import job

class Local(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.p = Path(tmp.name)

    def test_interrupt(self):
        _, out = launch.reserve(self.p, ["synthetic"])
        with self.assertRaises(KeyboardInterrupt):
            job.once(out,"synthetic",self.stop,None)
        self.assertTrue((out/"failure.json").exists())
        with self.assertRaises(RuntimeError):
            launch.reserve(self.p, [])

    def stop(self):
        raise KeyboardInterrupt

    def test_duplicate_before_output(self):
        launch.reserve(self.p, [])
        with self.assertRaises(FileExistsError):
            launch.reserve(self.p, [])

    def test_corrupt(self):
        p = self.p/"tiny"
        p.write_bytes(b"bad")
        with self.assertRaises(ValueError):
            job.verify(p,dict(bytes=3,sha256="0"*64))

    def test_settings(self):
        p = self.p/"config"
        p.write_text("1")
        m = self.p/"freeze.json"
        job.save(m,dict(files={"config":job.sha(p)}))
        p.write_text("2")
        with self.assertRaisesRegex(RuntimeError,"changed config"):
            launch.verify(self.p,job.sha(m))

    def test_wrong_run(self):
        (self.p/"approval.txt").write_text("AUTHORIZE other")
        with self.assertRaises(RuntimeError):
            launch.approval(self.p)

if __name__=="__main__":
    unittest.main(verbosity=2)
