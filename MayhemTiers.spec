from PyInstaller.utils.hooks import collect_submodules

a = Analysis(["main.py"], datas=[("assets/icon.ico", "assets"), ("assets/mayhem-tiers.lock", "assets"),
                                 ("assets/fonts", "assets/fonts"), ("assets/art", "assets/art")],
             hiddenimports=collect_submodules("winrt"), excludes=["pytest", "setuptools"])
# OpenCV's video codecs and cascade files are never used.
a.binaries = [b for b in a.binaries if "videoio_ffmpeg" not in b[0]]
a.datas = [d for d in a.datas if "haarcascade" not in d[0] and "tzdata" not in d[0]]
exe = EXE(PYZ(a.pure), a.scripts, a.binaries, a.datas, name="MayhemTiers", console=False, upx=False,
          icon="assets/icon.ico")
