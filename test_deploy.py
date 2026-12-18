import unittest,tempfile
from pathlib import Path
from deploy import activate,rollback,valid_version,install

class Tests(unittest.TestCase):
    def test_version(self):
        self.assertTrue(valid_version("v1.2"))
        self.assertFalse(valid_version("../escape"))
    def test_rollback(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            for v in ("v1","v2"):
                p=root/"releases"/v
                p.mkdir(parents=True)
                (p/"server").touch()
                (p/"server").chmod(0o755)
            activate(root,"v1")
            activate(root,"v2")
            rollback(root)
            self.assertEqual((root/"current").resolve(),root/"releases"/"v1")
    def test_reactivating_keeps_rollback_target(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            for v in ("v1","v2"):
                p=root/"releases"/v
                p.mkdir(parents=True)
                (p/"server").touch()
                (p/"server").chmod(0o755)
            for v in ("v1","v2","v2"):
                activate(root,v)
            rollback(root)
            self.assertEqual((root/"current").resolve(),root/"releases"/"v1")
    def test_rollback_without_previous(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(ValueError,"no previous"):
                rollback(Path(d))
    def test_root_accepts_legacy_name(self):
        from unittest.mock import patch
        from deploy import install_root
        with patch.dict("os.environ",{"NOVA_ROOT":"/old"},clear=True):
            self.assertEqual(install_root(),Path("/old"))
        with patch.dict("os.environ",{"NOVA_ROOT":"/old","TSACHI_ROOT":"/new"},clear=True):
            self.assertEqual(install_root(),Path("/new"))
        with patch.dict("os.environ",{},clear=True),self.assertRaises(ValueError):
            install_root()
    def test_reject_http(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                install(Path(d),"v1","http://example.com","a"*64)

    def test_redirect(self):
        from deploy import HTTPSRedirect
        with self.assertRaises(ValueError):
            HTTPSRedirect().redirect_request(None,None,302,"",{},"http://example.com")

    def test_digest_mismatch_preserves_current(self):
        from unittest.mock import patch, MagicMock
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            p=root/"releases"/"v1"
            p.mkdir(parents=True)
            (p/"server").touch()
            (p/"server").chmod(0o755)
            activate(root,"v1")
            response=MagicMock()
            response.__enter__.return_value=response
            response.geturl.return_value="https://example.com/server"
            response.read.side_effect=[b"untrusted",b""]
            with patch("deploy.urllib.request.build_opener") as opener:
                opener.return_value.open.return_value=response
                with self.assertRaisesRegex(ValueError,"SHA-256 mismatch"):
                    install(root,"v2","https://example.com/server","0"*64)
            self.assertFalse((root/"releases"/"v2").exists())
            self.assertEqual((root/"current").resolve(),p)
    def test_verified_install(self):
        from unittest.mock import patch, MagicMock
        import hashlib
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            response=MagicMock()
            response.__enter__.return_value=response
            response.geturl.return_value="https://example.com/server"
            response.read.side_effect=[b"trusted",b""]
            with patch("deploy.urllib.request.build_opener") as opener:
                opener.return_value.open.return_value=response
                install(root,"v1","https://example.com/server",hashlib.sha256(b"trusted").hexdigest())
            self.assertEqual((root/"current"/"server").read_bytes(),b"trusted")


    def test_stage_only_preserves_activation_and_rollback(self):
        import hashlib
        from unittest.mock import patch, MagicMock
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            for v in ("v1","v2"):
                p=root/"releases"/v
                p.mkdir(parents=True)
                (p/"server").touch()
                (p/"server").chmod(0o755)
                activate(root,v)
            response=MagicMock()
            response.__enter__.return_value=response
            response.geturl.return_value="https://example.com/server"
            response.read.side_effect=[b"new",b""]
            with patch("deploy.urllib.request.build_opener") as opener:
                opener.return_value.open.return_value=response
                install(root,"v3","https://example.com/server",hashlib.sha256(b"new").hexdigest(),activate_now=False)
            self.assertEqual((root/"current").readlink(),Path("releases/v2"))
            self.assertEqual((root/"previous").readlink(),Path("releases/v1"))
            self.assertEqual((root/"releases/v3/server").read_bytes(),b"new")
            activate(root,"v3")
            rollback(root)
            self.assertEqual((root/"current").readlink(),Path("releases/v2"))

    def test_reject_invalid_release_before_changing_links(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            for v in ("v1","v2","v3"):
                p=root/"releases"/v
                p.mkdir(parents=True)
                (p/"server").touch()
                if v!="v3":
                    (p/"server").chmod(0o755)
                    activate(root,v)
            with self.assertRaises(ValueError):
                activate(root,"v3")
            external=root/"outside"
            external.touch()
            external.chmod(0o755)
            binary=root/"releases/v3/server"
            binary.unlink()
            binary.symlink_to(external)
            with self.assertRaises(ValueError):
                activate(root,"v3")
            self.assertEqual((root/"current").readlink(),Path("releases/v2"))
            self.assertEqual((root/"previous").readlink(),Path("releases/v1"))

    def test_reject_release_directory_symlink(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            outside=root/"external"
            outside.mkdir()
            (outside/"server").touch()
            (outside/"server").chmod(0o755)
            (root/"releases").mkdir()
            (root/"releases/v1").symlink_to(outside)
            with self.assertRaises(ValueError):
                activate(root,"v1")
            self.assertFalse((root/"current").exists())

    def test_reject_corrupt_previous_target(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            p=root/"releases/v1"
            p.mkdir(parents=True)
            (p/"server").touch()
            (p/"server").chmod(0o755)
            activate(root,"v1")
            (root/"previous").symlink_to("../outside")
            with self.assertRaises(ValueError):
                rollback(root)
            self.assertEqual((root/"current").readlink(),Path("releases/v1"))

    def test_reject_nonlink_previous(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            for v in ("v1","v2"):
                p=root/"releases"/v
                p.mkdir(parents=True)
                (p/"server").touch()
                (p/"server").chmod(0o755)
            activate(root,"v1")
            (root/"previous").write_text("keep me")
            with self.assertRaises(ValueError):
                activate(root,"v2")
            self.assertEqual((root/"previous").read_text(),"keep me")
            self.assertEqual((root/"current").readlink(),Path("releases/v1"))


    def test_rollback_recovers_even_if_current_binary_missing(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            for v in ("v1","v2"):
                p=root/"releases"/v
                p.mkdir(parents=True)
                (p/"server").touch()
                (p/"server").chmod(0o755)
                activate(root,v)
            (root/"releases/v2/server").unlink()
            rollback(root)
            self.assertEqual((root/"current").readlink(),Path("releases/v1"))
            self.assertEqual((root/"previous").readlink(),Path("releases/v1"))
