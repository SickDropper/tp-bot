# -*- coding: utf-8 -*-
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
P = ROOT / "fp_inject.py"

P.write_text('''INIT = """
window.__fp = 1;
(() => {
  const d = %(device)s, cv = %(canvas_seed)d, av = %(audio_seed)d, maj = %(major)s;
  const N = Navigator.prototype;
  const def = (o, k, v) => { try {
    Object.defineProperty(o, k, {get: () => v, configurable: true});
  } catch (e) {} };

  def(N, 'platform', d.platform);
  def(N, 'hardwareConcurrency', d.cores);
  if (d.mem) def(N, 'deviceMemory', d.mem);
  def(N, 'maxTouchPoints', d.touch);
  def(N, 'webdriver', false);
  def(N, 'languages', [d.locale, d.lang, 'en']);

  const brands = [
    {brand: 'Google Chrome', version: maj},
    {brand: 'Chromium', version: maj},
    {brand: 'Not_A Brand', version: '24'},
  ];
  const pelne = [
    {brand: 'Google Chrome', version: maj + '.0.0.0'},
    {brand: 'Chromium', version: maj + '.0.0.0'},
    {brand: 'Not_A Brand', version: '24.0.0.0'},
  ];

  if (navigator.userAgentData) {
    try {
      const ua = navigator.userAgentData;
      def(ua, 'brands', brands);
      def(ua, 'platform', d.os);
      def(ua, 'mobile', d.mobile === '?1');
      NavigatorUAData.prototype.getHighEntropyValues = function (hints) {
        return Promise.resolve({
          brands: brands, fullVersionList: pelne,
          platform: d.os, platformVersion: d.osv,
          architecture: d.arch, bitness: '64', model: d.model,
          mobile: d.mobile === '?1', uaFullVersion: maj + '.0.0.0',
          wow64: false,
        });
      };
    } catch (e) {}
  }

  try {
    const fp = [
      {name: 'PDF Viewer', filename: 'internal-pdf-viewer', desc: 'Portable Document Format'},
      {name: 'Chrome PDF Viewer', filename: 'internal-pdf-viewer', desc: 'Portable Document Format'},
      {name: 'Chromium PDF Viewer', filename: 'internal-pdf-viewer', desc: 'Portable Document Format'},
    ];
    def(N, 'plugins', fp);
    def(N, 'mimeTypes', [{type: 'application/pdf'}, {type: 'text/pdf'}]);
  } catch (e) {}

  const gl1 = WebGLRenderingContext.prototype.getParameter;
  const gl2 = window.WebGL2RenderingContext
    ? WebGL2RenderingContext.prototype.getParameter : null;
  const podmien = (orig) => function (p) {
    if (p === 37445) return d.gl_vendor;
    if (p === 37446) return d.gl_renderer;
    if (p === 3379) return 16384;
    if (p === 34024) return 16384;
    if (p === 3386) return new Int32Array([16384, 16384]);
    if (p === 33901) return new Float32Array([1, 1]);
    if (p === 33902) return new Float32Array([1, 1]);
    return orig.call(this, p);
  };
  WebGLRenderingContext.prototype.getParameter = podmien(gl1);
  if (gl2) WebGL2RenderingContext.prototype.getParameter = podmien(gl2);

  let s = cv;
  const rnd = () => (s = (s * 1103515245 + 12345) & 0x7fffffff) / 0x7fffffff;
  const gid = CanvasRenderingContext2D.prototype.getImageData;
  CanvasRenderingContext2D.prototype.getImageData = function (x, y, w, h) {
    const img = gid.call(this, x, y, w, h); s = cv;
    for (let i = 0; i < img.data.length; i += 4)
      if (rnd() < 0.06) img.data[i] = (img.data[i] + (rnd() < 0.5 ? 1 : -1)) & 255;
    return img;
  };

  const mt = CanvasRenderingContext2D.prototype.measureText;
  CanvasRenderingContext2D.prototype.measureText = function (t) {
    const r = mt.call(this, t), w0 = r.width, k = 1 + (d.mtw || 0);
    try { Object.defineProperty(r, 'width',
      {get: () => w0 * k, configurable: true}); } catch (e) {}
    return r;
  };

  const tdu = HTMLCanvasElement.prototype.toDataURL;
  HTMLCanvasElement.prototype.toDataURL = function () {
    try {
      if (!this.__n) {
        this.__n = 1;
        const c2 = this.getContext('2d');
        if (c2) {
          s = cv;
          for (let i = 0; i < 32; i++) {
            c2.fillStyle = 'rgb(' + ((rnd() * 255) | 0) + ',' +
              ((rnd() * 255) | 0) + ',' + ((rnd() * 255) | 0) + ')';
            c2.fillRect((rnd() * this.width) | 0, (rnd() * this.height) | 0, 1, 1);
          }
        }
      }
    } catch (e) {}
    return tdu.apply(this, arguments);
  };

  const gfd = AnalyserNode.prototype.getFloatFrequencyData;
  AnalyserNode.prototype.getFloatFrequencyData = function (a) {
    gfd.call(this, a); s = av;
    for (let i = 0; i < a.length; i++) a[i] += (rnd() - 0.5) * 0.02;
  };

  try {
    const chk = document.fonts.check.bind(document.fonts);
    const brak = d.fonts_missing || [];
    document.fonts.check = function (f, t) {
      const fam = String(f || '');
      if (brak.some(x => fam.includes(x))) return false;
      return chk(f, t);
    };
  } catch (e) {}
})();
"""

PROBE = """() => {
  const c = document.createElement('canvas'); c.width = 220; c.height = 40;
  const ctx = c.getContext('2d');
  ctx.textBaseline = 'top'; ctx.font = '14px Arial';
  ctx.fillStyle = '#069'; ctx.fillText('Trustpilot 12345', 2, 15);
  let w = null, ext = null;
  try {
    w = c.getContext('webgl') || c.getContext('experimental-webgl');
    if (w) ext = w.getExtension('WEBGL_debug_renderer_info');
  } catch (e) {}
  const url = c.toDataURL();
  let h = 0;
  for (let i = 0; i < url.length; i++) h = (h * 31 + url.charCodeAt(i)) | 0;
  return {
    marker: window.__fp || 0,
    ua: navigator.userAgent, platform: navigator.platform,
    cores: navigator.hardwareConcurrency, dpr: devicePixelRatio,
    screen: [screen.width, screen.height],
    tz: Intl.DateTimeFormat().resolvedOptions().timeZone,
    lang: navigator.language, webdriver: navigator.webdriver,
    fonts: navigator.platform === 'Win32'
      ? [document.fonts.check('12px "Segoe UI"')]
      : [document.fonts.check('12px "Segoe UI"')],
    gl: (w && ext) ? w.getParameter(ext.UNMASKED_RENDERER_WEBGL) : null,
    glmax: (w && ext) ? w.getParameter(0x0D33) : null,
    canvas: (h >>> 0).toString(16) + ':' + url.length
  };
}
"""


class FpMismatch(Exception):
    pass


def check(obs, ident):
    d = ident["device"]
    if obs.get("marker") != 1:
        raise FpMismatch("init script nie zadzialal")
    for name, got, want in [
        ("ua", obs["ua"], ident["ua"]),
        ("platform", obs["platform"], d["platform"]),
        ("cores", obs["cores"], d["cores"]),
        ("dpr", obs["dpr"], d["dpr"]),
        ("screen", tuple(obs["screen"]), d["screen"]),
        ("tz", obs["tz"], ident["tz"]),
        ("lang", obs["lang"], ident["locale"]),
        ("fonts", obs["fonts"][0], d["os"] != "Android"),
    ]:
        if got != want:
            raise FpMismatch(name + ": " + str(got) + " != " + str(want))
    if obs["gl"] is not None and obs["gl"] != d["gl_renderer"]:
        raise FpMismatch("gl: " + str(obs["gl"]) + " != " + d["gl_renderer"])
    if obs["webdriver"] is not False:
        raise FpMismatch("webdriver: " + repr(obs["webdriver"]))
''', encoding="utf-8")
print("fp_inject.py: UA-CH, fonty, limity GL, measureText")
