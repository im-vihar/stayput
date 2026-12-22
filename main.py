import os, subprocess, tempfile
import webview

# single instance: close the previous stayput before opening
pidfile = os.path.join(tempfile.gettempdir(), "stayput.pid")
try:
    old = int(open(pidfile).read())
    if old != os.getpid():
        subprocess.run(["taskkill", "/PID", str(old), "/F"], capture_output=True)
except Exception:
    pass
open(pidfile, "w").write(str(os.getpid()))

if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    webview.create_window("stayput", os.path.join(here, "index.html"),
                          width=720, height=520, min_size=(520, 420))
    webview.start()
