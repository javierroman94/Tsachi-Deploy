import argparse, hashlib, os, re, sys, tempfile, urllib.request, fcntl
from pathlib import Path
from urllib.parse import urlparse

def install_root():
    """TSACHI_ROOT; acepta NOVA_ROOT durante la transición."""
    value=os.environ.get("TSACHI_ROOT") or os.environ.get("NOVA_ROOT")
    if not value:
        raise ValueError("set TSACHI_ROOT to an absolute directory")
    root=Path(value)
    if not root.is_absolute():
        raise ValueError("TSACHI_ROOT must be absolute")
    return root

def valid_version(v):
    return bool(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}",v))

def releases_dir(root):
    releases=root/"releases"
    if releases.is_symlink():
        raise ValueError("releases must not be a symbolic link")
    return releases

def release_target(root, version):
    """Only an executable in an ordinary release directory can be activated."""
    if not valid_version(version):
        raise ValueError("invalid release")
    directory=releases_dir(root)/version
    if directory.is_symlink() or not directory.is_dir():
        raise ValueError("invalid release directory")
    binary=directory/"server"
    if binary.is_symlink():
        # The only supported alias is created by bundle.py, inside this release.
        if os.readlink(binary)!="horizon-server":
            raise ValueError("invalid server symlink")
        binary=directory/"horizon-server"
    if binary.is_symlink() or not binary.is_file() or not os.access(binary,os.X_OK):
        raise ValueError("missing executable server")
    return "releases/"+version

def linked_target(root, name, *, check_executable=True):
    link=root/name
    if not link.is_symlink():
        if link.exists():
            raise ValueError(name+" must be a symbolic link")
        return None
    target=os.readlink(link)
    version=target.removeprefix("releases/")
    if target!="releases/"+version or not valid_version(version):
        raise ValueError("invalid "+name+" target")
    if check_executable:
        release_target(root,version)
    return target

def activate(root, version):
    target=release_target(root,version)
    old=linked_target(root,"current",check_executable=False)
    if old==target:
        return  # ya está activa: no perder la versión anterior para rollback
    previous=root/"previous"
    if previous.exists() and not previous.is_symlink():
        raise ValueError("previous must be a symbolic link")
    if old:
        try:
            release_target(root,old.removeprefix("releases/"))
        except ValueError:
            pass  # keep the known rollback pointer if the old binary is broken
        else:
            swap_link(root,"previous",old)
    swap_link(root,"current",target)

def swap_link(root,name,target):
    with tempfile.TemporaryDirectory(dir=root) as d:
        link=Path(d)/"link"
        link.symlink_to(target)
        os.replace(link,root/name)

class HTTPSRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urlparse(newurl).scheme != "https":
            raise ValueError("non-HTTPS redirect")
        return super().redirect_request(req, fp, code, msg, headers, newurl)

def install(root,version,url,digest,*,activate_now=True):
    if not valid_version(version) or urlparse(url).scheme!="https" or not re.fullmatch(r"[a-fA-F0-9]{64}",digest):
        raise ValueError("invalid version, HTTPS URL or SHA-256")
    releases=releases_dir(root)
    releases.mkdir(exist_ok=True)
    dest=releases/version
    if dest.exists() or dest.is_symlink():
        raise FileExistsError(dest)
    with tempfile.TemporaryDirectory(dir=releases) as d:
        stage=Path(d)/"release"
        stage.mkdir()
        binary=stage/"server"
        h=hashlib.sha256()
        with urllib.request.build_opener(HTTPSRedirect()).open(url,timeout=30) as response, binary.open("wb") as out:
            if urlparse(response.geturl()).scheme!="https":
                raise ValueError("non-HTTPS redirect")
            total=0
            while chunk:=response.read(1024*1024):
                total+=len(chunk)
                if total>1024**3:
                    raise ValueError("artifact too large")
                h.update(chunk)
                out.write(chunk)
        if h.hexdigest()!=digest.lower():
            raise ValueError("SHA-256 mismatch")
        binary.chmod(0o755)
        stage.rename(dest)
    if activate_now:
        activate(root,version)

def rollback(root):
    target=linked_target(root,"previous")
    if target is None:
        raise ValueError("no previous release to roll back to")
    activate(root,target.removeprefix("releases/"))

def main():
    p=argparse.ArgumentParser()
    sub=p.add_subparsers(dest="command",required=True)
    i=sub.add_parser("install")
    for arg in ("version","url","sha256"):
        i.add_argument(arg)
    i.add_argument("--stage-only",action="store_true",help="verify and install without changing current or previous")
    sub.add_parser("activate").add_argument("version")
    sub.add_parser("rollback")
    sub.add_parser("status")
    a=p.parse_args()
    root=install_root()
    root.mkdir(parents=True,exist_ok=True)
    with (root/".lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        if a.command=="install":
            install(root,a.version,a.url,a.sha256,activate_now=not a.stage_only)
        elif a.command=="activate":
            activate(root,a.version)
        elif a.command=="rollback":
            rollback(root)
        else:
            for name in ("current","previous"):
                link=root/name
                print(name+": "+(os.readlink(link) if link.is_symlink() else "(none)"))

if __name__=="__main__":
    try:
        main()
    except (ValueError,OSError) as error:
        sys.exit("error: "+(str(error) or type(error).__name__))
