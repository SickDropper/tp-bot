"""Generator profili urzadzen. Kazde zlozenie jest praktycznie jednorazowe."""
import hashlib
import random

_SYS = {
    "win": dict(
        os="Windows",
        ua_plat=["Windows NT 10.0; Win64; x64"],
        platform="Win32",
        ch_platform='"Windows"',
        mobile="?0",
        touch=0,
        dpr=[1.0, 1.25, 1.5],
        cores=[4, 6, 8, 12, 16],
        screens=[(1366, 768), (1440, 900), (1536, 864), (1600, 900),
                 (1680, 1050), (1920, 1080), (2560, 1440)],
        gl=[
            ("Google Inc. (NVIDIA)",
             "ANGLE (NVIDIA, NVIDIA GeForce GTX 1650 Direct3D11 vs_5_0 ps_5_0, D3D11)"),
            ("Google Inc. (NVIDIA)",
             "ANGLE (NVIDIA, NVIDIA GeForce RTX 3060 Direct3D11 vs_5_0 ps_5_0, D3D11)"),
            ("Google Inc. (NVIDIA)",
             "ANGLE (NVIDIA, NVIDIA GeForce RTX 4060 Direct3D11 vs_5_0 ps_5_0, D3D11)"),
            ("Google Inc. (Intel)",
             "ANGLE (Intel, Intel(R) UHD Graphics 620 Direct3D11 vs_5_0 ps_5_0, D3D11)"),
            ("Google Inc. (Intel)",
             "ANGLE (Intel, Intel(R) UHD Graphics 730 Direct3D11 vs_5_0 ps_5_0, D3D11)"),
            ("Google Inc. (AMD)",
             "ANGLE (AMD, AMD Radeon RX 6600 Direct3D11 vs_5_0 ps_5_0, D3D11)"),
        ],
    ),
    "mac": dict(
        os="macOS",
        ua_plat=["Macintosh; Intel Mac OS X 10_15_7"],
        platform="MacIntel",
        ch_platform='"macOS"',
        mobile="?0",
        touch=0,
        dpr=[2.0],
        cores=[8, 10],
        screens=[(1440, 900), (1512, 982), (1728, 1117), (2560, 1440)],
        gl=[
            ("Google Inc. (Apple)",
             "ANGLE (Apple, ANGLE Metal Renderer: Apple M1, Unspecified Version)"),
            ("Google Inc. (Apple)",
             "ANGLE (Apple, ANGLE Metal Renderer: Apple M2, Unspecified Version)"),
            ("Google Inc. (Apple)",
             "ANGLE (Apple, ANGLE Metal Renderer: Apple M3, Unspecified Version)"),
        ],
    ),
    "android": dict(
        os="Android",
        ua_plat=["Linux; Android 13; Pixel 7", "Linux; Android 14; Pixel 8",
                 "Linux; Android 13; SM-S911B", "Linux; Android 14; SM-S921B",
                 "Linux; Android 13; CPH2451"],
        platform="Linux armv8l",
        ch_platform='"Android"',
        mobile="?1",
        touch=5,
        dpr=[2.625, 2.75, 3.0],
        cores=[6, 8],
        screens=[(360, 800), (384, 854), (393, 873), (411, 891), (412, 915)],
        gl=[
            ("Google Inc. (ARM)",
             "ANGLE (ARM, Mali-G715, OpenGL ES 3.2)"),
            ("Google Inc. (ARM)",
             "ANGLE (ARM, Mali-G710, OpenGL ES 3.2)"),
            ("Qualcomm",
             "ANGLE (Qualcomm, Adreno (TM) 740, OpenGL ES 3.2)"),
            ("Qualcomm",
             "ANGLE (Qualcomm, Adreno (TM) 730, OpenGL ES 3.2)"),
        ],
    ),
}

_RODZINY = ("win", "mac", "android")
_WAGI = (55, 20, 25)

_AWARYJNY = dict(
    id="d-awaryjny", os="Windows",
    ua_plat="Windows NT 10.0; Win64; x64", platform="Win32",
    ch_platform='"Windows"', mobile="?0",
    gl_vendor="Google Inc. (Intel)",
    gl_renderer="ANGLE (Intel, Intel(R) UHD Graphics 630 Direct3D11 vs_5_0 ps_5_0, D3D11)",
    screen=(1920, 1080), dpr=1.0, cores=8, mem=8, touch=0,
    arch="x86", model="", osv="15.0.0", mtw=0.0,
    fonts_missing=["Roboto", "Noto Sans"],
)


def _skrot(dev):
    surowe = repr((dev["os"], dev["ua_plat"], dev["platform"],
                   dev["gl_renderer"], dev["screen"], dev["dpr"],
                   dev["cores"], dev["mem"], dev.get("model", "")))
    return "d" + hashlib.sha1(surowe.encode()).hexdigest()[:10]


def build(rnd=None):
    rnd = rnd or random
    try:
        rodzina = rnd.choices(_RODZINY, weights=_WAGI)[0]
        s = _SYS[rodzina]
        cores = rnd.choice(s["cores"])
        mem = 4 if cores <= 4 else 8
        gl_vendor, gl_renderer = rnd.choice(s["gl"])
        dev = dict(
            id="",
            os=s["os"],
            ua_plat=rnd.choice(s["ua_plat"]),
            platform=s["platform"],
            ch_platform=s["ch_platform"],
            mobile=s["mobile"],
            gl_vendor=gl_vendor,
            gl_renderer=gl_renderer,
            screen=rnd.choice(s["screens"]),
            dpr=rnd.choice(s["dpr"]),
            cores=cores,
            mem=mem,
            touch=s["touch"],
        )
        dev["arch"] = "arm" if rodzina == "android" else "x86"
        dev["model"] = (dev["ua_plat"].split("; ")[-1]
                        if rodzina == "android" else "")
        dev["osv"] = {"win": "15.0.0", "mac": "14.6.0",
                      "android": "14.0.0"}[rodzina]
        dev["mtw"] = rnd.uniform(-0.005, 0.005)
        dev["fonts_missing"] = (["Segoe UI", "Calibri", "Cambria"]
                                if rodzina == "android" else
                                ["Roboto", "Noto Sans", "Droid Sans"]
                                if rodzina == "mac" else
                                ["SF Pro", "Helvetica Neue", "Menlo"])
        dev["id"] = _skrot(dev)
        return dev
    except Exception:
        return dict(_AWARYJNY)


DEVICES = [build(random.Random(i)) for i in range(12)]
MOBILE = [d for d in DEVICES if d["touch"]]
DESKTOP = [d for d in DEVICES if not d["touch"]]
