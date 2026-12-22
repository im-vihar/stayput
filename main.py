import json, os, subprocess, tempfile, winreg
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

DATA_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "stayput")
DATA_FILE = os.path.join(DATA_DIR, "presets.jsonc")

class Api:
    def load_presets(self):
        try:
            with open(DATA_FILE, encoding="utf-8") as f:
                text = "\n".join(l for l in f if not l.strip().startswith("//"))
            return json.loads(text)
        except Exception:
            return {"presets": [], "applied": None}

    def list_apps(self):
        # ponytail: installed apps from uninstall registry, like Settings > Apps
        apps = {}
        roots = [(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
                 (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
                 (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall")]
        for hive, path in roots:
            try:
                key = winreg.OpenKey(hive, path)
            except OSError:
                continue
            for i in range(winreg.QueryInfoKey(key)[0]):
                try:
                    sub = winreg.OpenKey(key, winreg.EnumKey(key, i))
                    name = winreg.QueryValueEx(sub, "DisplayName")[0].strip()
                    try:
                        if winreg.QueryValueEx(sub, "SystemComponent")[0]:
                            continue
                    except OSError:
                        pass
                    if name:
                        apps[name.lower()] = name
                except OSError:
                    pass
        return sorted(apps.values(), key=str.lower)

    def save_presets(self, data):
        os.makedirs(DATA_DIR, exist_ok=True)
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            f.write("// stayput block presets\n")
            json.dump(data, f, indent=2)
        return True

if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    webview.create_window("stayput", os.path.join(here, "index.html"),
                          width=720, height=520, min_size=(520, 420),
                          js_api=Api())
    webview.start()
