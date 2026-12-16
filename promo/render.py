"""Render the promo (index.html) to stills or to an MP4, using the system Chrome through Playwright.

    python render.py stills 0.5 2.6 4.9      -> frames/still_0.50.png ...
    python render.py sheet                   -> frames/contact.png (a grid of frames, for review)
    python render.py video [out.mp4]         -> internship-desk-promo.mp4 (1080x1350, 30 fps, H.264)

Every frame is posed by window.__render(t), screenshotted, and handed to Chrome's own H.264 encoder
(WebCodecs) in a second page; mp4mux.js wraps the result in an MP4 file. No ffmpeg needed.
"""
import base64
import pathlib
import sys
import time

from playwright.sync_api import sync_playwright

HERE = pathlib.Path(__file__).resolve().parent
W, H = 1080, 1350


def open_stage(p):
    browser = p.chromium.launch(channel="chrome")
    page = browser.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
    page.goto((HERE / "index.html").as_uri() + "?render")
    page.evaluate("window.__ready")
    page.evaluate("document.fonts.ready")
    return browser, page


def pose(page, t):
    page.evaluate("t => window.__render(t)", t)


def stills(times):
    out = HERE / "frames"
    out.mkdir(exist_ok=True)
    with sync_playwright() as p:
        browser, page = open_stage(p)
        for t in times:
            pose(page, t)
            page.screenshot(path=str(out / f"still_{t:05.2f}.png"))
            print("wrote", out / f"still_{t:05.2f}.png")
        browser.close()


def sheet(step=0.5, cols=6, scale=0.25, times=None):
    """One image with a frame every `step` seconds (or at `times`), for a quick review."""
    with sync_playwright() as p:
        browser, page = open_stage(p)
        dur = page.evaluate("window.__DUR")
        if times is None:
            times = [i * step for i in range(int(dur / step) + 1)]
        shots = []
        for t in times:
            pose(page, t)
            shots.append((t, base64.b64encode(page.screenshot(type="jpeg", quality=80)).decode()))
        tw, th = int(W * scale), int(H * scale)
        rows = (len(shots) + cols - 1) // cols
        html = f"<body style='margin:0;background:#222;width:{cols*(tw+6)}px'>" + "".join(
            f"<div style='display:inline-block;margin:3px;position:relative'><img src='data:image/jpeg;base64,{b}' width={tw} height={th}>"
            f"<span style='position:absolute;left:4px;top:2px;font:bold 14px sans-serif;color:#fff;background:#000a;padding:1px 4px'>{t:.2f}</span></div>"
            for t, b in shots) + "</body>"
        sp = browser.new_page(viewport={"width": cols * (tw + 6), "height": rows * (th + 6)})
        sp.set_content(html)
        out = HERE / "frames"
        out.mkdir(exist_ok=True)
        sp.screenshot(path=str(out / "contact.png"), full_page=True)
        print("wrote", out / "contact.png")
        browser.close()


ENCODER_JS = """
async ({w, h, fps, bitrate}) => {
  const codecs = ['avc1.640028', 'avc1.4D4028', 'avc1.42E028'];
  let config = null;
  for (const codec of codecs) {
    const c = {codec, width: w, height: h, bitrate, framerate: fps, avc: {format: 'avc'}, bitrateMode: 'variable', latencyMode: 'quality'};
    const r = await VideoEncoder.isConfigSupported(c);
    if (r.supported) { config = c; break; }
  }
  if (!config) throw new Error('No H.264 encoder in this Chrome');
  window.__chunks = [];
  window.__desc = null;
  window.__enc = new VideoEncoder({
    output: (chunk, meta) => {
      if (meta && meta.decoderConfig && meta.decoderConfig.description && !window.__desc)
        window.__desc = new Uint8Array(meta.decoderConfig.description);
      const b = new Uint8Array(chunk.byteLength);
      chunk.copyTo(b);
      window.__chunks.push({data: b, key: chunk.type === 'key', ts: chunk.timestamp});
    },
    error: (e) => { window.__err = String(e); },
  });
  window.__enc.configure(config);
  return config.codec;
}
"""

FRAME_JS = """
async ({b64, i, fps, gop}) => {
  const bin = Uint8Array.from(atob(b64), c => c.charCodeAt(0));
  const bmp = await createImageBitmap(new Blob([bin], {type: 'image/png'}));
  const f = new VideoFrame(bmp, {timestamp: Math.round(i * 1e6 / fps), duration: Math.round(1e6 / fps)});
  window.__enc.encode(f, {keyFrame: i % gop === 0});
  f.close(); bmp.close();
  while (window.__enc.encodeQueueSize > 4) await new Promise(r => setTimeout(r, 5));
  if (window.__err) throw new Error(window.__err);
}
"""

FINISH_JS = """
async ({w, h, fps}) => {
  await window.__enc.flush();
  const bytes = window.__mp4mux({width: w, height: h, fps, avcC: window.__desc, chunks: window.__chunks});
  let s = '';
  for (let i = 0; i < bytes.length; i += 0x8000) s += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
  return btoa(s);
}
"""


def video(out_path, fps=30, bitrate=14_000_000):
    out_path = pathlib.Path(out_path)
    started = time.time()
    with sync_playwright() as p:
        browser, page = open_stage(p)
        dur = page.evaluate("window.__DUR")
        enc = browser.new_page()
        enc.goto((HERE / "encoder.html").as_uri())
        codec = enc.evaluate(ENCODER_JS, {"w": W, "h": H, "fps": fps, "bitrate": bitrate})
        n = int(round(dur * fps)) + 1
        print(f"encoding {n} frames with {codec}")
        for i in range(n):
            pose(page, i / fps)
            png = page.screenshot(type="png")
            enc.evaluate(FRAME_JS, {"b64": base64.b64encode(png).decode(), "i": i, "fps": fps, "gop": fps * 2})
            if i % 60 == 0:
                print(f"  frame {i}/{n}")
        b64 = enc.evaluate(FINISH_JS, {"w": W, "h": H, "fps": fps})
        out_path.write_bytes(base64.b64decode(b64))
        browser.close()
    print(f"wrote {out_path} ({out_path.stat().st_size/1e6:.1f} MB) in {time.time()-started:.0f}s")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "sheet"
    if cmd == "stills":
        stills([float(x) for x in sys.argv[2:]])
    elif cmd == "sheet":
        sheet(step=float(sys.argv[2]) if len(sys.argv) > 2 else 0.5)
    elif cmd == "grid":
        ts = [float(x) for x in sys.argv[2:]]
        sheet(cols=min(5, len(ts)), scale=0.4, times=ts)
    elif cmd == "video":
        video(sys.argv[2] if len(sys.argv) > 2 else HERE / "internship-desk-promo.mp4")
