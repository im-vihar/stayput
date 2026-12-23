import base64, ctypes, hashlib, json, os, socket, struct, subprocess, tempfile, threading, time, uuid, winreg

# never flash console windows from the frozen exe
_NO_WINDOW = {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {}
_run = subprocess.run
def _quiet_run(*args, **kwargs):
    kwargs.setdefault("creationflags", subprocess.CREATE_NO_WINDOW)
    return _run(*args, **kwargs)
subprocess.run = _quiet_run
import webbrowser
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
# clean stale site blocks from a previous crashed/closed session
try:
    _hosts = r"C:\Windows\System32\drivers\etc\hosts"
    _lines = [l for l in open(_hosts).read().splitlines() if "# stayput" not in l]
    open(_hosts, "w").write("\n".join(_lines) + "\n")
    subprocess.run(["netsh", "advfirewall", "firewall", "delete", "rule", "name=stayput-sites"], capture_output=True)
    subprocess.run(["ipconfig", "/flushdns"], capture_output=True)
except Exception:
    pass


DATA_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "stayput")
DATA_FILE = os.path.join(DATA_DIR, "presets.jsonc")

class Api:

    # discord rich presence via pypresence
    _rpc = None
    def discord_presence(self, details, state=""):
        try:
            from pypresence import Presence
            if not self._rpc:
                self._rpc = Presence("1585129523819708438")  # public client id
                self._rpc.connect()
            self._rpc.update(details=details, state=state, start=int(time.time()), large_image="logo", large_text="stayput",
                             buttons=[{"label": "github repo", "url": "https://github.com/im-vihar/stayput"},
                                      {"label": "made by vihar modugula", "url": "https://github.com/im-vihar"}])
            return True
        except Exception:
            self._rpc = None
            return False
    def discord_clear(self):
        try:
            if self._rpc:
                self._rpc.clear()
        except Exception:
            self._rpc = None

    def open_url(self, url):
        webbrowser.open(url)

    def __init__(self):
        self._blocked_exes = {}  # exe basename lower -> display name
        self._events = []
        self._blocking = False

    def _resolve_exes(self, name):
        # internalise: app display name -> exe basenames windows actually runs
        exes = set()
        icon = self._display_icon(name)
        if icon:
            exe = icon.split(",")[0].strip().strip('"')
            if exe.lower().endswith(".exe"):
                exes.add(os.path.basename(exe).lower())
        # store/start apps: AppID like Claude_pzs8sxrjxfjjc!Claude -> Claude.exe
        try:
            out = subprocess.run(
                ["powershell", "-Command",
                 f"(Get-StartApps | Where-Object Name -eq '{name}').AppID"],
                capture_output=True, text=True, timeout=20).stdout.strip()
            for line in out.splitlines():
                if "!" in line:
                    part = line.split("!")[-1].strip().lower()
                    if part not in ("app", "application"):
                        exes.add(part + ".exe")
                elif line.lower().endswith(".exe"):
                    exes.add(os.path.basename(line.strip()).lower())
        except Exception:
            pass
        exes.add(name.lower().replace(" ", "") + ".exe")
        exes.add(name.lower() + ".exe")
        return exes

    def start_blocking(self, app_names):
        self._blocked_exes = {}
        for name in app_names:
            for exe in self._resolve_exes(name):
                self._blocked_exes[exe] = name
        if not self._blocking:
            self._blocking = True
            threading.Thread(target=self._block_loop, daemon=True).start()
        return sorted(self._blocked_exes)

    def stop_blocking(self):
        self._blocking = False
        self._blocked_exes = {}
        return True

    def _block_loop(self):
        while self._blocking:
            try:
                out = subprocess.run(["tasklist", "/FO", "CSV", "/NH"],
                                     capture_output=True, text=True, timeout=15).stdout
                running = {line.split('","')[0].strip('"').lower()
                           for line in out.splitlines() if line.strip()}
                for exe in running & set(self._blocked_exes):
                    subprocess.run(["taskkill", "/IM", exe, "/F"], capture_output=True)
                    self._events.append(self._blocked_exes[exe])
                    self._focus()
            except Exception:
                pass
            time.sleep(1)

    def _focus(self):
        try:
            hwnd = ctypes.windll.user32.FindWindowW(None, "stayput")
            if hwnd:
                ctypes.windll.user32.ShowWindow(hwnd, 9)  # restore
                ctypes.windll.user32.SetForegroundWindow(hwnd)
        except Exception:
            pass

    def poll_blocked(self):
        events, self._events = self._events, []
        return events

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
    here = getattr(__import__("sys"), "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    webview.create_window("stayput", os.path.join(here, "index.html"),
                          width=720, height=520, min_size=(520, 420),
                          background_color="#1a1a1a", hidden=True,
                          js_api=Api())
    window = webview.windows[0]
    def _tray():
        try:
            import pystray
            from PIL import Image
            icon = pystray.Icon("stayput", Image.open(os.path.join(here, "icon.png")), "stayput",
                                menu=pystray.Menu(
                                    pystray.MenuItem("open stayput", lambda: (window.show(), window.restore())),
                                    pystray.MenuItem("quit", lambda: (icon.stop(), window.destroy()))))
            icon.run()
        except Exception:
            pass
    threading.Thread(target=_tray, daemon=True).start()
    window.events.minimized += lambda: window.hide()
    window.events.loaded += lambda: window.show()
    webview.start(icon=os.path.join(here, "icon.ico"))
