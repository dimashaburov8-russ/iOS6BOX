import urllib.request, zipfile, io, pathlib
u="https://nightly.link/namde-v/lighttouch-cross/workflows/windows-ci/main/swift-LightTouchDevice-windows-x86_64.zip"
with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0"}),timeout=180) as r:
 data=r.read()
print("downloaded",len(data))
out=pathlib.Path(__file__).resolve().parent/"firmwarekit"
z=zipfile.ZipFile(io.BytesIO(data))
print(z.namelist())
z.extractall(out)
