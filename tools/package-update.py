"""Build a release package. Run with a stable VERSION and upload the ZIP to GitHub Releases.

    python tools/package-update.py OUT.zip            every app file (Deja_VU1.zip: first downloads, the paste
                                                      blocks and updaters from 0.20.94 on)
    python tools/package-update.py --legacy OUT.zip   without the folders updaters from before 0.20.89 refuse
                                                      (deja-vu1-update.zip, the name those updaters look for)
"""
import pathlib
import re
import subprocess
import sys
import zipfile
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'backend'))
import app_updates  # noqa: E402
args = [a for a in sys.argv[1:] if a != '--legacy']
legacy = '--legacy' in sys.argv[1:]
version = app_updates.version()
if not re.fullmatch(r'\d+\.\d+\.\d+', version):
    sys.exit('Set VERSION to the stable release number first, for example 0.1.0')
output = pathlib.Path(args[0] if args else '/tmp/deja-vu1-update.zip')
files = subprocess.check_output(['git', 'ls-files'], cwd=ROOT, text=True).splitlines()
with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED) as archive:
    for name in files:
        if not app_updates.allowed_path(name):
            continue
        if legacy and name.split('/')[0] in app_updates.LEGACY_LEAVES_OUT:
            continue
        archive.write(ROOT / name, name)
print(output)
