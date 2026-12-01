INIT = """
window.__fp = 1;
(() => {
  const d = %(device)s, cv = %(canvas_seed)d, av = %(audio_seed)d;
  const N = Navigator.prototype;
  const def = (o, k, v) => { try {
    Object.defineProperty(o, k, {get: () => v, configurable: true});
  } catch (e) {} };

  def(N, 'platform', d.platform);
  def(N, 'hardwareConcurrency', d.cores);
  if (d.mem) def(N, 'deviceMemory', d.mem);
  def(N, 'maxTouchPoints', d.touch);
  def(N, 'webdriver', false);

  if (navigator.userAgentData) {
    try {
      const orig = NavigatorUAData.prototype.getHighEntropyValues;
      NavigatorUAData.prototype.getHighEntropyValues = function (hints) {
        return orig.call(this, hints).then(r => Object.assign(r, {
          platform: d.os, platformVersion: '', architecture: 'x86', bitness: '64',
          model: '', uaFullVersion: (navigator.userAgent.split('/')[1] || '')
        }));
      };
      def(navigator.userAgentData, 'platform', d.os);
      def(navigator.userAgentData, 'mobile', d.mobile === '?1');
    } catch (e) {}
  }

  const gl = WebGLRenderingContext.prototype.getParameter;
  WebGLRenderingContext.prototype.getParameter = function (p) {
    if (p === 37445) return d.gl_vendor;
    if (p === 37446) return d.gl_renderer;
    return gl.call(this, p);
  };

  let s = cv;
  const rnd = () => (s = (s * 1103515245 + 12345) & 0x7fffffff) / 0x7fffffff;
  const gid = CanvasRenderingContext2D.prototype.getImageData;
  CanvasRenderingContext2D.prototype.getImageData = function (x, y, w, h) {
    const img = gid.call(this, x, y, w, h); s = cv;
    for (let i = 0; i < img.data.length; i += 4)
      if (rnd() < 0.06) img.data[i] = (img.data[i] + (rnd() < 0.5 ? 1 : -1)) & 255;
    return img;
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
    gl: (w && ext) ? w.getParameter(ext.UNMASKED_RENDERER_WEBGL) : null,
    canvas: (h >>> 0).toString(16) + ':' + url.length
  };
}"""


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
    ]:
        if got != want:
            raise FpMismatch(name + ": " + str(got) + " != " + str(want))
    if obs["gl"] is not None and obs["gl"] != d["gl_renderer"]:
        raise FpMismatch("gl: " + str(obs["gl"]) + " != " + d["gl_renderer"])
    if obs["webdriver"] is not False:
        raise FpMismatch("webdriver: " + repr(obs["webdriver"]))
