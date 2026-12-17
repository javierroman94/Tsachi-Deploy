"""Verified local tar.gz staging for complete engine distributions."""
import argparse
import fcntl
import hashlib
import os
import re
import shutil
import sys
import tarfile
import tempfile
from pathlib import Path, PurePosixPath
from deploy import valid_version, activate, install_root, releases_dir

MAX_BYTES=2*1024**3
MAX_FILES=10000

def unpack(archive, target):
    total=0
    with tarfile.open(archive,"r:gz") as tar:
        for count, member in enumerate(tar,1):
            if count>MAX_FILES:
                raise ValueError("too many archive members")
            p=PurePosixPath(member.name)
            if p.is_absolute() or ".." in p.parts or not p.parts:
                raise ValueError("unsafe archive path")
            out=target.joinpath(*p.parts)
            if member.isdir():
                out.mkdir(parents=True,exist_ok=True)
                continue
            if not member.isfile() or member.issparse():
                raise ValueError("unsupported archive member")
            total+=member.size
            if total>MAX_BYTES:
                raise ValueError("archive too large")
            out.parent.mkdir(parents=True,exist_ok=True)
            with tar.extractfile(member) as src, out.open("xb") as dst:
                shutil.copyfileobj(src,dst)
            out.chmod(0o755 if member.mode & 0o111 else 0o644)

def install_bundle(root,version,archive,digest,*,activate_now=True):
    root,archive=Path(root),Path(archive)
    if not valid_version(version) or not re.fullmatch(r"[a-fA-F0-9]{64}",digest):
        raise ValueError("invalid version or SHA-256")
    if not root.is_absolute():
        raise ValueError("absolute root required")
    root.mkdir(parents=True,exist_ok=True)
    with (root/".lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        releases=releases_dir(root)
        releases.mkdir(exist_ok=True)
        dest=releases/version
        if dest.exists() or dest.is_symlink():
            raise FileExistsError(dest)
        with tempfile.TemporaryDirectory(dir=releases) as tmp:
            temp=Path(tmp)
            snapshot=temp/"archive.tar.gz"
            h=hashlib.sha256()
            size=0
            with archive.open("rb") as src,snapshot.open("xb") as dst:
                while chunk:=src.read(1024*1024):
                    size+=len(chunk)
                    if size>MAX_BYTES:
                        raise ValueError("archive too large")
                    h.update(chunk)
                    dst.write(chunk)
            if h.hexdigest()!=digest.lower():
                raise ValueError("SHA-256 mismatch")
            stage=temp/"release"
            stage.mkdir()
            unpack(snapshot,stage)
            # Official Linux releases wrap their files in a single named directory.
            wrapped=stage/"horizon-server-linux-x86_64"
            if not (stage/"horizon-server").exists() and wrapped.is_dir() and list(stage.iterdir())==[wrapped]:
                stage=wrapped
            engine=stage/"horizon-server"
            if not engine.is_file() or not os.access(engine,os.X_OK):
                raise ValueError("missing executable horizon-server at archive root")
            if (stage/"server").exists():
                raise ValueError("reserved launcher filename")
            (stage/"server").symlink_to("horizon-server")
            stage.rename(dest)
        if activate_now:
            activate(root,version)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("version")
    p.add_argument("archive")
    p.add_argument("sha256")
    p.add_argument("--stage-only",action="store_true",help="verify and install without changing current or previous")
    a=p.parse_args()
    try:
        install_bundle(install_root(),a.version,a.archive,a.sha256,activate_now=not a.stage_only)
    except (ValueError,OSError,tarfile.TarError) as error:
        sys.exit("error: "+(str(error) or type(error).__name__))
