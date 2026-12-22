"""Optional preview helper: render an SVG to a PNG with headless Chrome.

Usage: python3 tools/diagrams/render.py diagrams/network-diagram.svg out.png 1300 960
Set CHROME to the browser path if it is not in a standard location.
"""
import os, pathlib, shutil, subprocess, sys, tempfile, time
CANDIDATES = [os.environ.get("CHROME", ""), r"C:\Program Files\Google\Chrome\Application\chrome.exe",
              "/usr/bin/google-chrome", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"]
CH = next((c for c in CANDIDATES if c and os.path.exists(c)), "chrome")
def shot(svg_path, png_path, w, h, budget=0):
    url = "file:///" + str(pathlib.Path(svg_path).resolve()).replace("\\", "/")
    png = str(pathlib.Path(png_path).resolve())
    for attempt in range(3):
        prof = tempfile.mkdtemp(prefix="chp-")
        try:
            args = [CH, "--headless=new", "--disable-gpu", "--no-sandbox", "--user-data-dir=" + prof, "--hide-scrollbars",
                    "--screenshot=" + png, "--window-size=%d,%d" % (w, h)]
            if budget:
                args.append("--virtual-time-budget=%d" % budget)
            subprocess.run(args + [url], capture_output=True, timeout=120)
        except Exception as e:
            print("render error", e)
        finally:
            time.sleep(0.5)
            shutil.rmtree(prof, ignore_errors=True)
        if os.path.exists(png):
            return True
    return False


if __name__ == "__main__":
    svg, png, w, h = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
    print("ok" if shot(svg, png, w, h) else "render failed")
