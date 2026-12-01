UA = {
    "win": ("Mozilla/5.0 ({plat}) AppleWebKit/537.36 (KHTML, like Gecko)"
            " Chrome/{v}.0.0.0 Safari/537.36"),
    "mac": ("Mozilla/5.0 ({plat}) AppleWebKit/537.36 (KHTML, like Gecko)"
            " Chrome/{v}.0.0.0 Safari/537.36"),
    "android": ("Mozilla/5.0 ({plat}) AppleWebKit/537.36 (KHTML, like Gecko)"
                " Chrome/{v}.0.0.0 Mobile Safari/537.36"),
    "ios": ("Mozilla/5.0 ({plat}) AppleWebKit/605.1.15 (KHTML, like Gecko)"
            " CriOS/{v}.0.0.0 Mobile/15E148 Safari/604.1"),
}

DEVICES = [
    dict(id="win11-rtx3060", os="Windows", ua_kind="win",
         ua_plat="Windows NT 10.0; Win64; x64",
         platform="Win32", ch_platform='"Windows"', mobile="?0",
         gl_vendor="Google Inc. (NVIDIA)",
         gl_renderer="ANGLE (NVIDIA, NVIDIA GeForce RTX 3060 Direct3D11 vs_5_0 ps_5_0, D3D11)",
         screen=(1920, 1080), dpr=1.0, cores=8, mem=8, touch=0),
    dict(id="win10-uhd620", os="Windows", ua_kind="win",
         ua_plat="Windows NT 10.0; Win64; x64",
         platform="Win32", ch_platform='"Windows"', mobile="?0",
         gl_vendor="Google Inc. (Intel)",
         gl_renderer="ANGLE (Intel, Intel(R) UHD Graphics 620 Direct3D11 vs_5_0 ps_5_0, D3D11)",
         screen=(1536, 864), dpr=1.25, cores=4, mem=8, touch=0),
    dict(id="macbook-m2", os="macOS", ua_kind="mac",
         ua_plat="Macintosh; Intel Mac OS X 10_15_7",
         platform="MacIntel", ch_platform='"macOS"', mobile="?0",
         gl_vendor="Google Inc. (Apple)",
         gl_renderer="ANGLE (Apple, ANGLE Metal Renderer: Apple M2, Unspecified Version)",
         screen=(1512, 982), dpr=2.0, cores=8, mem=8, touch=0),
    dict(id="pixel8", os="Android", ua_kind="android",
         ua_plat="Linux; Android 14; Pixel 8",
         platform="Linux armv8l", ch_platform='"Android"', mobile="?1",
         gl_vendor="Google Inc. (ARM)",
         gl_renderer="ANGLE (ARM, Mali-G715, OpenGL ES 3.2)",
         screen=(412, 915), dpr=2.625, cores=8, mem=8, touch=5),
    dict(id="iphone15", os="iOS", ua_kind="ios",
         ua_plat="iPhone; CPU iPhone OS 17_5 like Mac OS X",
         platform="iPhone", ch_platform='"iOS"', mobile="?1",
         gl_vendor="Apple Inc.", gl_renderer="Apple GPU",
         screen=(393, 852), dpr=3.0, cores=6, mem=None, touch=5),
]

MOBILE = [d for d in DEVICES if d["touch"]]
DESKTOP = [d for d in DEVICES if not d["touch"]]


def ua_for(dev, major):
    return UA[dev["ua_kind"]].format(plat=dev["ua_plat"], v=major)
