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

def activate(root, version):
    if not valid_version(version) or not (root/"releases"/version/"server").is_file():
        raise ValueError("invalid release")
    current=root/"current"
    old=os.readlink(current) if current.is_symlink() else None
    if old=="releases/"+version:
        return  # ya está activa: no perder la versión anterior para rollback
    if old:
        swap_link(root,"previous",old)
    swap_link(root,"current","releases/"+version)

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

def install(root,version,url,digest):
    if not valid_version(version) or urlparse(url).scheme!="https" or not re.fullmatch(r"[a-fA-F0-9]{64}",digest):
        raise ValueError("invalid version, HTTPS URL or SHA-256")
    releases=root/"releases"
    releases.mkdir(exist_ok=True)
    dest=releases/version
    if dest.exists():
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
    activate(root,version)

def rollback(root):
    if not (root/"previous").is_symlink():
        raise ValueError("no previous release to roll back to")
    target=os.readlink(root/"previous")
    version=target.removeprefix("releases/")
    if target!="releases/"+version:
        raise ValueError("invalid rollback target")
    activate(root,version)

def main():
    p=argparse.ArgumentParser()
    sub=p.add_subparsers(dest="command",required=True)
    i=sub.add_parser("install")
    for arg in ("version","url","sha256"):
        i.add_argument(arg)
    sub.add_parser("activate").add_argument("version")
    sub.add_parser("rollback")
    sub.add_parser("status")
    a=p.parse_args()
    root=install_root()
    root.mkdir(parents=True,exist_ok=True)
    with (root/".lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        if a.command=="install":
            install(root,a.version,a.url,a.sha256)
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
