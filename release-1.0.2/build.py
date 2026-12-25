from concurrent.futures import ThreadPoolExecutor
from hashlib import file_digest, sha256
from pathlib import Path, PurePosixPath
from zipfile import ZipFile
import json, subprocess

src = Path(__file__).resolve().parent
out = Path("release-output")
out.mkdir(exist_ok=True)

def digest(path):
    with path.open("rb") as f:
        return file_digest(f, "sha256").hexdigest()

def build(item):
    profile, p = item
    raw = out / (profile + ".source")
    subprocess.run(["curl","--fail","--silent","--show-error","--location",
                    "--retry","5","--retry-all-errors","--max-time","1800",
                    "--output",str(raw),p["url"]],check=True)
    assert digest(raw)==p["base_sha"]
    target=out/f"g-lands-{profile}.zip"
    with ZipFile(raw) as base,ZipFile(target,"w",allowZip64=True) as rebuilt:
        for e in p["entries"]:
            path=PurePosixPath(e["path"])
            assert not path.is_absolute() and ".." not in path.parts
            data=(src/e["overlay"]).read_bytes() if "overlay" in e else base.read(e["base"])
            assert sha256(data).hexdigest()==e["sha256"],(profile,path)
            rebuilt.writestr(str(path),data,compress_type=e["method"])
    with ZipFile(target) as check:
        assert check.testzip() is None
        assert check.namelist()==[e["path"] for e in p["entries"]]
    raw.unlink()
    return target.name,{"sha256":digest(target),"size":target.stat().st_size}

plan=json.loads((src/"plan.json").read_bytes())
with ThreadPoolExecutor(max_workers=3) as tasks:
    verified=dict(tasks.map(build,plan.items()))
(out/"SHA256SUMS-1.0.2.json").write_text(json.dumps(verified,indent=2)+"\n",encoding="utf-8")
