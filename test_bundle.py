import hashlib, io, tarfile, tempfile, unittest
from pathlib import Path
from bundle import install_bundle

class BundleTests(unittest.TestCase):
    def make(self, root, name="horizon-server", kind=tarfile.REGTYPE):
        archive=root/"bundle.tar.gz"
        with tarfile.open(archive,"w:gz") as t:
            member=tarfile.TarInfo(name)
            member.type=kind
            member.mode=0o755
            if kind==tarfile.REGTYPE:
                member.size=4
                t.addfile(member,io.BytesIO(b"test"))
            else:
                member.linkname="/etc/passwd"
                t.addfile(member)
        return archive,hashlib.sha256(archive.read_bytes()).hexdigest()
    def test_install(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            archive,digest=self.make(root)
            install_bundle(root,"v1",archive,digest)
            self.assertEqual((root/"current/server").read_bytes(),b"test")
    def test_official_wrapper(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            archive,digest=self.make(root,"horizon-server-linux-x86_64/horizon-server")
            install_bundle(root,"v1",archive,digest)
            self.assertEqual((root/"current/server").read_bytes(),b"test")
    def test_traversal(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            archive,digest=self.make(root,"../escape")
            with self.assertRaises(ValueError):
                install_bundle(root,"v1",archive,digest)
            self.assertFalse((root/"current").exists())
    def test_symlink(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            archive,digest=self.make(root,"horizon-server",tarfile.SYMTYPE)
            with self.assertRaises(ValueError):
                install_bundle(root,"v1",archive,digest)
    def test_digest(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            archive,digest=self.make(root)
            with self.assertRaises(ValueError):
                install_bundle(root,"v1",archive,"0"*64)
            self.assertFalse((root/"current").exists())


    def test_stage_only_does_not_activate_bundle(self):
        from deploy import activate
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            archive,digest=self.make(root)
            install_bundle(root,"v1",archive,digest)
            install_bundle(root,"v2",archive,digest,activate_now=False)
            self.assertEqual((root/"current").readlink(),Path("releases/v1"))
            self.assertFalse((root/"previous").exists())
            self.assertEqual((root/"releases/v2/server").read_bytes(),b"test")
            activate(root,"v2")
            self.assertEqual((root/"previous").readlink(),Path("releases/v1"))
