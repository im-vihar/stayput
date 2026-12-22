import base64, hashlib, json, os, subprocess, tempfile, winreg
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
        # start menu + store apps (claude etc) via Get-StartApps, same as windows search
        try:
            out = subprocess.run(
                ["powershell", "-Command", "Get-StartApps | ForEach-Object { $_.Name }"],
                capture_output=True, text=True, timeout=30).stdout
            for name in out.splitlines():
                name = name.strip()
                if name:
                    apps.setdefault(name.lower(), name)
        except Exception:
            pass
        # currently running gui processes (geometry dash from downloads etc)
        try:
            out = subprocess.run(
                ["powershell", "-Command",
                 "Get-Process | Where-Object { $_.MainWindowTitle } | ForEach-Object { $_.ProcessName }"],
                capture_output=True, text=True, timeout=30).stdout
            existing = {n.lower().replace(' ', '') for n in apps.values()}
            for name in out.splitlines():
                name = name.strip()
                if name and name.lower() not in apps and name.lower().replace(' ', '') not in existing:
                    apps[name.lower()] = name
        except Exception:
            pass
        return sorted(apps.values(), key=str.lower)

    def _display_icon(self, name):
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
                    if winreg.QueryValueEx(sub, "DisplayName")[0].strip().lower() == name.lower():
                        return winreg.QueryValueEx(sub, "DisplayIcon")[0]
                except OSError:
                    pass
        return None

    def app_icon(self, name):
        # ponytail: extract via powershell System.Drawing, cache png in appdata
        try:
            icon = self._display_icon(name)
            if icon:
                exe = icon.split(",")[0].strip().strip('"')
            else:
                out = subprocess.run(
                    ["powershell", "-Command",
                     f"(Get-Process -Name '{name}' -ErrorAction SilentlyContinue | Select-Object -First 1).Path"],
                    capture_output=True, text=True, timeout=20).stdout.strip()
                exe = out
            if not exe:
                return None
            if not os.path.exists(exe):
                return None
            cache = os.path.join(DATA_DIR, "icons")
            os.makedirs(cache, exist_ok=True)
            png = os.path.join(cache, hashlib.md5(name.lower().encode()).hexdigest() + ".png")
            if not os.path.exists(png):
                if exe.lower().endswith(".ico"):
                    from PIL import Image
                    Image.open(exe).save(png)
                else:
                    ps = ("Add-Type -AssemblyName System.Drawing; "
                          f"$i=[System.Drawing.Icon]::ExtractAssociatedIcon('{exe}'); "
                          f"if($i){{$i.ToBitmap().Save('{png}')}}")
                    subprocess.run(["powershell", "-Command", ps], capture_output=True, timeout=20)
            if os.path.exists(png):
                return "data:image/png;base64," + base64.b64encode(open(png, "rb").read()).decode()
        except Exception:
            pass
        return None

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
