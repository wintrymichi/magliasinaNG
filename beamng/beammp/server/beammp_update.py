#!/usr/bin/env python3
"""Keeps the MagliasinaNG BeamMP server up to date (map zips, BeamMP-Server binary, this script).

Run every 15 minutes by beammp-update.timer (see README.md next to this file). One run:

1. reads beammp_update.json (next to this script) and the server's ServerConfig.toml (Port, IP,
   InformationPacket, ResourceFolder, Map; the AuthKey line is never read into memory as a value);
2. looks up the newest map release of wintrymichi/magliasinaNG (channel "stable" or "nightly") and the
   newest BeamMP-Server release, and downloads what is new into a staging folder (.part files, resume,
   sha256 check against the release digest, free-space check);
3. asks the running server for its player count (the BeamMP "I" query on the local port) and applies the
   staged updates only when it is empty: 0 players on two replies about 35 s apart (the reply is the last
   heartbeat, up to ~30 s old) and no TCP connection from another host on the server port. Then: stop,
   swap files, start, check that the server answers again; when it does not, everything is put back and
   the server is started again. A server the updater stopped is always started again (also after a crash
   of this script: "stopped_by_updater" in status.json, checked at the next run);
4. replaces itself with the copy on the configured branch (self_update_branch) when that copy compiles and
   runs, also when the run itself failed (so a fix on GitHub can heal a broken updater).

Only magliaso_pura*.zip files in Resources/Client are ever moved; every other mod stays as it is.
The zips keep the release's file names and bytes (the players' launcher pre-places the same files in
the BeamMP client cache, keyed by sha256).

Python 3.8+, standard library only.
"""

from __future__ import annotations

import argparse
import fcntl
import fnmatch
import hashlib
import json
import logging
import logging.handlers
import os
import platform
import py_compile
import re
import ipaddress
import shlex
import shutil
import signal
import socket
import struct
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

SCRIPT_ID = "magliasinaNG-beammp-update"  # a self-update must contain this marker
SCRIPT_VERSION = "1.1.0"
MAP_REPO = "wintrymichi/magliasinaNG"
BEAMMP_REPO = "BeamMP/BeamMP-Server"
API = "https://api.github.com/repos/"
SELF_URL = ("https://raw.githubusercontent.com/wintrymichi/magliasinaNG/{branch}/"
            "beamng/beammp/server/beammp_update.py")
MAP_GLOB = "magliaso_pura*.zip"
MAP_INFO = "/levels/magliaso_pura/info.json"
MOVE_TMP = ".magliasina-move"  # suffix of a copy in progress (a move across file systems)
USER_AGENT = "magliasinaNG-beammp-update/" + SCRIPT_VERSION

DEFAULTS = {
    "server_dir": "",                # folder with the BeamMP-Server binary and ServerConfig.toml
    "server_binary": "BeamMP-Server",  # file name (or path) of the binary the server runs from
    "config_file": "ServerConfig.toml",
    "state_dir": "",                 # staging, backups, status.json, log; default: next to this script
    "restart": {
        "method": "auto",            # auto | systemd | command
        "unit": "beammp.service",
        "systemctl": "sudo -n systemctl",  # systemd method, start/stop: must match the sudoers rule exactly
        "start_cmd": "",             # command method: shell command run in server_dir (empty: start the binary)
        "stop_cmd": "",              # command method: shell command (empty: SIGTERM to the server process)
        "stop_timeout_s": 60,
    },
    "channel": "stable",             # stable (newest release with map zips) | nightly (pre-release "nightly")
    "enforce_map": False,            # true: also set Map = MAP_INFO in ServerConfig.toml (restart at 0 players)
    "update_map": True,
    "update_beammp": True,
    "beammp_asset": "auto",          # or an exact asset name like BeamMP-Server.ubuntu.24.04.x86_64
    "self_update": True,
    "self_update_branch": "main",    # branch of wintrymichi/magliasinaNG the updater updates itself from
    "self_update_url": "",           # overrides the URL (tests)
    "force_restart_after_hours": 0,  # 0 = never; otherwise restart (at 0 players) after this many hours
    "verify_timeout_s": 180,
    "verify_extra_s_new_map": 600,   # the server hashes new zips (2.5 GB) before it opens the port
    "empty_recheck_s": 35,           # second player query after this many seconds (the reply can be ~30 s old)
    "free_space_margin_gb": 2,
    "query_host": "auto",            # auto: 127.0.0.1 then ::1 (or ServerConfig IP when it is a fixed one)
    "port": 0,                       # 0: read from ServerConfig.toml
}

log = logging.getLogger("beammp_update")


class UpdateError(Exception):
    pass


# ---------------------------------------------------------------------------------------------- helpers

def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def parse_version(text: str):
    m = re.search(r"(\d+)\.(\d+)\.(\d+)", text or "")
    return tuple(int(x) for x in m.groups()) if m else None


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(4 << 20), b""):
            h.update(block)
    return h.hexdigest()


def asset_sha(asset: dict):
    d = asset.get("digest") or ""
    return d.split(":", 1)[1].lower() if d.startswith("sha256:") else None


def move(src: str, dst: str) -> None:
    """Rename when on one file system; otherwise copy to dst + MOVE_TMP, rename that, delete src.
    A copy cut off half-way leaves no partial file under dst's name (the temp copy is removed)."""
    try:
        os.replace(src, dst)
        return
    except OSError:
        if not os.path.exists(src):
            raise
    tmp = dst + MOVE_TMP
    try:
        shutil.copy2(src, tmp)
        os.replace(tmp, dst)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise
    os.remove(src)


def write_json_atomic(path: str, data) -> None:
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, sort_keys=True)
        f.write("\n")
    os.replace(tmp, path)


def deep_merge(base: dict, over: dict) -> dict:
    out = dict(base)
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = v
    return out


# ------------------------------------------------------------------------------------------------- http

def _request(url: str, api: bool):
    headers = {"User-Agent": USER_AGENT}
    if api:
        headers["Accept"] = "application/vnd.github+json"
        token = os.environ.get("GITHUB_TOKEN", "").strip()
        if token and url.startswith("https://api.github.com/"):
            headers["Authorization"] = "Bearer " + token
    return urllib.request.Request(url, headers=headers)


def fetch_json(url: str):
    with urllib.request.urlopen(_request(url, True), timeout=60) as r:
        return json.loads(r.read().decode("utf-8"))


def fetch_bytes(url: str) -> bytes:
    with urllib.request.urlopen(_request(url, False), timeout=60) as r:
        return r.read()


def download(url: str, dest: str, size: int, sha: str | None) -> None:
    """Download url to dest through dest.part (resumed when possible) and check size and sha256."""
    part = dest + ".part"
    have = os.path.getsize(part) if os.path.exists(part) else 0
    if have > size:
        os.remove(part)
        have = 0
    if have < size:
        req = _request(url, False)
        if have and url.startswith("http"):
            req.add_header("Range", "bytes=%d-" % have)
        with urllib.request.urlopen(req, timeout=120) as r:
            status = getattr(r, "status", 200)
            mode = "ab" if (have and status == 206) else "wb"
            if mode == "wb":
                have = 0
            log.info("downloading %s (%.1f MB, from byte %d)", os.path.basename(dest), size / 1e6, have)
            with open(part, mode) as f:
                for block in iter(lambda: r.read(1 << 20), b""):
                    f.write(block)
    got = os.path.getsize(part)
    if got != size:
        raise UpdateError("%s: size %d, expected %d" % (os.path.basename(dest), got, size))
    if sha:
        real = sha256_file(part)
        if real != sha:
            os.remove(part)
            raise UpdateError("%s: sha256 %s does not match the release digest %s"
                              % (os.path.basename(dest), real, sha))
    else:
        log.warning("%s: the release has no sha256 digest, checked the size only", os.path.basename(dest))
    os.replace(part, dest)


# ------------------------------------------------------------------------------------- server config

def _toml_value(raw: str):
    raw = raw.strip()
    if raw[:1] in ('"', "'"):
        q = raw[0]
        end = raw.find(q, 1)
        while q == '"' and end > 0 and raw[end - 1] == "\\":
            end = raw.find(q, end + 1)
        return raw[1:end] if end > 0 else raw[1:]
    raw = raw.split("#", 1)[0].strip()
    if raw in ("true", "false"):
        return raw == "true"
    try:
        return int(raw)
    except ValueError:
        return raw


def read_server_config(path: str) -> dict:
    """The [General] keys the updater needs. AuthKey (and Password) are skipped, never stored."""
    wanted = {"Port", "IP", "InformationPacket", "ResourceFolder", "Map", "Private"}
    out = {}
    section = ""
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            s = line.strip()
            if s.startswith("["):
                section = s.strip("[]").strip()
                continue
            if section != "General" or "=" not in s or s.startswith("#"):
                continue
            key, raw = s.split("=", 1)
            key = key.strip()
            if key in wanted:
                out[key] = _toml_value(raw)
    return out


def ensure_map_setting(path: str):
    """Make [General] Map = MAP_INFO. Changes only that line. Returns (changed, old Map value or None).
    No backup copy of the file is made: it holds the AuthKey. The caller keeps the old value in status.json."""
    with open(path, "rb") as f:
        data = f.read()
    lines = data.splitlines(keepends=True)
    section = ""
    general_at = None
    for i, line in enumerate(lines):
        s = line.decode("utf-8", "replace").strip()
        if s.startswith("["):
            section = s.strip("[]").strip()
            if section == "General":
                general_at = i
            continue
        if section == "General":
            m = re.match(rb"^(\s*)Map(\s*)=(.*?)(\r?\n)?$", line)
            if m:
                old = _toml_value(m.group(3).decode("utf-8", "replace"))
                if old == MAP_INFO:
                    return False, old
                lines[i] = m.group(1) + b'Map = "' + MAP_INFO.encode() + b'"' + (m.group(4) or b"")
                break
    else:
        old = None
        if general_at is None:
            raise UpdateError("ServerConfig.toml has no [General] section")
        eol = b"\r\n" if lines[general_at].endswith(b"\r\n") else b"\n"
        lines.insert(general_at + 1, b'Map = "' + MAP_INFO.encode() + b'"' + eol)
    mode = os.stat(path).st_mode & 0o777
    tmp = path + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, mode)
    with os.fdopen(fd, "wb") as f:
        f.write(b"".join(lines))
    os.chmod(tmp, mode)
    os.replace(tmp, path)
    log.info("ServerConfig.toml: Map set to %s (it was %r)", MAP_INFO, old)
    return True, old


# ----------------------------------------------------------------------------------------- info query

def query_info(host: str, port: int, timeout: float = 5.0):
    """BeamMP "I" query. Returns ("down", None), ("empty", None) or ("ok", dict)."""
    try:
        with socket.create_connection((host, port), timeout=timeout) as s:
            s.settimeout(timeout)
            s.sendall(b"I")
            head = b""
            while len(head) < 4:
                chunk = s.recv(4 - len(head))
                if not chunk:
                    break
                head += chunk
            if len(head) < 4:
                return ("empty", None) if head == b"" else ("down", None)
            (n,) = struct.unpack("<i", head)
            if n <= 0:
                return ("empty", None)
            body = b""
            while len(body) < min(n, 1 << 20):
                chunk = s.recv(min(n, 1 << 20) - len(body))
                if not chunk:
                    break
                body += chunk
    except OSError:
        return ("down", None)
    text = body.decode("utf-8", "replace")
    try:
        info = json.loads(text)
    except ValueError:
        info = {k: v[-1] for k, v in urllib.parse.parse_qs(text).items()} if "players=" in text else None
    return ("ok", info) if isinstance(info, dict) else ("empty", None)


def mod_names(modlist) -> set:
    """Names in the "modlist" of the info reply ("/a.zip;/b.zip;" or "/a;/b;"), without .zip."""
    out = set()
    for t in str(modlist or "").split(";"):
        t = t.strip().rsplit("/", 1)[-1]
        if t.lower().endswith(".zip"):
            t = t[:-4]
        if t:
            out.add(t)
    return out


def _proc_addr(hexaddr: str):
    raw = bytes.fromhex(hexaddr)
    # /proc/net/tcp*: the address is a sequence of 32-bit words in host (little-endian) order
    raw = b"".join(raw[i:i + 4][::-1] for i in range(0, len(raw), 4))
    return ipaddress.ip_address(raw)


def remote_connections(port: int, paths=("/proc/net/tcp", "/proc/net/tcp6")) -> list:
    """Established TCP connections to local port `port` from other hosts (loopback ones, such as our own
    "I" query, are left out). Returns ["addr:port", ...]."""
    out = []
    for path in paths:
        try:
            with open(path, encoding="ascii", errors="replace") as f:
                rows = f.read().splitlines()[1:]
        except OSError:
            continue
        for row in rows:
            parts = row.split()
            if len(parts) < 4 or parts[3] != "01":  # 01 = ESTABLISHED
                continue
            try:
                laddr, lport = parts[1].split(":")
                raddr, rport = parts[2].split(":")
                if int(lport, 16) != port:
                    continue
                ip = _proc_addr(raddr)
            except ValueError:
                continue
            mapped = getattr(ip, "ipv4_mapped", None)
            if ip.is_loopback or (mapped is not None and mapped.is_loopback):
                continue
            out.append("%s:%d" % (mapped or ip, int(rport, 16)))
    return out


def player_count(info) -> int | None:
    try:
        return int(str(info.get("players", "")).strip())
    except (ValueError, AttributeError):
        return None


# ------------------------------------------------------------------------------------------- releases

def pick_map_release(releases: list, channel: str):
    def map_assets(rel):
        return [a for a in rel.get("assets", []) if fnmatch.fnmatch(a.get("name", ""), MAP_GLOB)]

    cands = []
    for rel in releases:
        if rel.get("draft") or not map_assets(rel):
            continue
        if channel == "nightly":
            if rel.get("tag_name") == "nightly":
                cands.append(rel)
        elif not rel.get("prerelease"):
            cands.append(rel)
    if not cands:
        return None
    rel = max(cands, key=lambda r: r.get("published_at") or r.get("created_at") or "")
    assets = [{"name": a["name"], "size": int(a["size"]), "sha256": asset_sha(a),
               "url": a["browser_download_url"]} for a in map_assets(rel)]
    return {"tag": rel["tag_name"], "assets": sorted(assets, key=lambda a: a["name"])}


def map_fingerprint(assets: list) -> str:
    return ";".join("%s:%s:%s" % (a["name"], a["size"], a.get("sha256") or "") for a in
                    sorted(assets, key=lambda a: a["name"]))


def os_release(path: str = "/etc/os-release") -> dict:
    out = {}
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                if "=" in line:
                    k, v = line.rstrip("\n").split("=", 1)
                    out[k] = v.strip().strip('"')
    except OSError:
        pass
    return out


def pick_beammp_asset(names: list, osr: dict, machine: str):
    """Asset for this host: exact distro+version+arch, else the newest same-distro build not newer than
    the host. Returns (name or None, reason)."""
    arch = {"x86_64": "x86_64", "amd64": "x86_64", "aarch64": "arm64", "arm64": "arm64"}.get(machine, machine)
    distro = osr.get("ID", "")
    ver = osr.get("VERSION_ID", "")
    exact = "BeamMP-Server.%s.%s.%s" % (distro, ver, arch)
    if exact in names:
        return exact, "exact match for %s %s %s" % (distro, ver, arch)
    hostv = tuple(int(x) for x in re.findall(r"\d+", ver)) or (0,)
    best = None
    for n in names:
        m = re.match(r"^BeamMP-Server\.([a-z]+)\.([\d.]+)\.([a-z0-9_]+)$", n)
        if not m or m.group(1) != distro or m.group(3) != arch:
            continue
        v = tuple(int(x) for x in m.group(2).split("."))
        if v <= hostv and (best is None or v > best[0]):
            best = (v, n)
    if best:
        return best[1], "no build for %s %s, using the newest older one" % (distro, ver)
    return None, "no BeamMP-Server build for %s %s %s among %s" % (distro, ver, arch, sorted(names))


# --------------------------------------------------------------------------------------------- server

class Server:
    def __init__(self, cfg: dict, state_dir: str):
        self.cfg = cfg
        self.dir = os.path.abspath(os.path.expanduser(cfg["server_dir"]))
        b = cfg["server_binary"]
        self.binary = b if os.path.isabs(b) else os.path.join(self.dir, b)
        self.config_path = os.path.join(self.dir, cfg["config_file"])
        self.state_dir = state_dir
        self.r = cfg["restart"]

    # -- settings
    def settings(self) -> dict:
        return read_server_config(self.config_path) if os.path.exists(self.config_path) else {}

    def port(self) -> int:
        return int(self.cfg.get("port") or self.settings().get("Port") or 30814)

    def client_dir(self) -> str:
        res = self.settings().get("ResourceFolder") or "Resources"
        res = res if os.path.isabs(res) else os.path.join(self.dir, res)
        return os.path.join(res, "Client")

    def hosts(self) -> list:
        if self.cfg.get("query_host", "auto") != "auto":
            return [self.cfg["query_host"]]
        ip = str(self.settings().get("IP", "::"))
        if ip in ("", "::", "0.0.0.0"):
            return ["127.0.0.1", "::1"]
        return [ip]

    def query(self):
        last = ("down", None)
        for h in self.hosts():
            last = query_info(h, self.port())
            if last[0] != "down":
                return last
        return last

    def remote_connections(self) -> list:
        return remote_connections(self.port())

    # -- process
    def pids(self) -> list:
        want = os.path.realpath(self.binary)
        out = []
        for d in os.listdir("/proc"):
            if not d.isdigit():
                continue
            try:
                exe = os.readlink("/proc/%s/exe" % d)
            except OSError:
                continue
            if exe.endswith(" (deleted)"):
                exe = exe[:-10]
            if exe == want:
                out.append(int(d))
        return out

    def systemctl_cmd(self, *args, sudo=False) -> list:
        """systemctl command line. start/stop (sudo=True) use restart.systemctl ("sudo -n systemctl"), which
        must match the sudoers rule of the server's user word for word (also the unit name)."""
        if sudo and os.geteuid() != 0:
            return shlex.split(self.r.get("systemctl") or "sudo -n systemctl") + list(args)
        return ["systemctl"] + list(args)

    def _systemctl(self, *args, sudo=False):
        return subprocess.run(self.systemctl_cmd(*args, sudo=sudo), stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, universal_newlines=True, timeout=180)

    def _systemctl_or_fail(self, action: str) -> None:
        cmd = self.systemctl_cmd(action, self.r["unit"], sudo=True)
        try:
            p = self._systemctl(action, self.r["unit"], sudo=True)
            rc, out = p.returncode, p.stdout.strip()
        except (OSError, subprocess.SubprocessError) as e:
            rc, out = -1, str(e)
        if rc != 0:
            user = os.environ.get("USER") or str(os.geteuid())
            raise UpdateError(
                "`%s` failed (exit %d): %s. The sudoers rule of user %s must allow exactly this command "
                "without a password (`sudo -n -l` lists the rules); or set restart.systemctl in "
                "beammp_update.json" % (" ".join(cmd), rc, out[-300:], user))

    def method(self) -> str:
        m = self.r.get("method", "auto")
        if m != "auto":
            return m
        if shutil.which("systemctl"):
            try:
                if self._systemctl("is-active", self.r["unit"]).stdout.strip() in ("active", "activating"):
                    return "systemd"
                enabled = self._systemctl("is-enabled", self.r["unit"]).stdout.strip() == "enabled"
                if enabled and not self.pids():
                    return "systemd"
            except (OSError, subprocess.SubprocessError):
                pass
        return "command"

    def stop(self) -> None:
        method = self.method()
        log.info("stopping the server (%s)", method)
        timeout = float(self.r.get("stop_timeout_s", 60))
        if method == "systemd":
            self._systemctl_or_fail("stop")
        elif self.r.get("stop_cmd"):
            subprocess.run(self.r["stop_cmd"], shell=True, cwd=self.dir, timeout=timeout + 30)
        else:
            for pid in self.pids():
                os.kill(pid, signal.SIGTERM)
        end = time.time() + timeout
        while time.time() < end:
            if not self.pids() and self.query()[0] == "down":
                return
            time.sleep(1)
        for pid in self.pids():
            log.warning("server pid %d still running after %ds, SIGKILL", pid, timeout)
            os.kill(pid, signal.SIGKILL)
        time.sleep(2)
        if self.pids() or self.query()[0] != "down":
            raise UpdateError("the server still runs after the stop: nothing was changed")

    def start(self) -> None:
        method = self.method() if self.r.get("method", "auto") != "auto" else self._start_method()
        log.info("starting the server (%s)", method)
        if method == "systemd":
            self._systemctl_or_fail("start")
            return
        if self.r.get("start_cmd"):
            cmd, shell = self.r["start_cmd"], True
        else:
            cmd, shell = [self.binary], False
        out = open(os.path.join(self.state_dir, "server_console.log"), "ab")
        subprocess.Popen(cmd, shell=shell, cwd=self.dir, stdin=subprocess.DEVNULL, stdout=out,
                         stderr=subprocess.STDOUT, start_new_session=True)
        out.close()

    def _start_method(self) -> str:
        # The server is stopped here, so "auto" cannot look at is-active: use the unit when it is enabled.
        if shutil.which("systemctl"):
            try:
                if self._systemctl("is-enabled", self.r["unit"]).stdout.strip() == "enabled":
                    return "systemd"
            except (OSError, subprocess.SubprocessError):
                pass
        return "command"

    def wait_up(self, timeout: float, expect_mods=(), expect_version=None) -> bool:
        """True once the server answers the info query with its data (and the expected mods / version).
        An empty reply is not enough: it comes before the first heartbeat, so keep polling."""
        end = time.time() + timeout
        while time.time() < end:
            state, info = self.query()
            if state == "ok":
                names = mod_names(info.get("modlist", ""))
                ok_mods = mod_names(";".join(expect_mods)) <= names
                ok_ver = expect_version is None or parse_version(info.get("version", "")) == expect_version
                if ok_mods and ok_ver:
                    return True
            time.sleep(2)
        return False

    def binary_version(self, path: str | None = None):
        path = path or self.binary
        try:
            with tempfile.TemporaryDirectory() as tmp:
                p = subprocess.run([path, "--version"], cwd=tmp, stdout=subprocess.PIPE,
                                   stderr=subprocess.STDOUT, timeout=30, stdin=subprocess.DEVNULL)
            return parse_version(p.stdout.decode("utf-8", "replace"))
        except (OSError, subprocess.SubprocessError):
            return None


# -------------------------------------------------------------------------------------------- updater

class Updater:
    def __init__(self, cfg: dict, script_path: str, dry_run=False, force=False):
        self.cfg = cfg
        self.script = script_path
        self.state_dir = os.path.abspath(cfg.get("state_dir") or os.path.dirname(script_path))
        self.dry = dry_run
        self.force = force
        self.server = Server(cfg, self.state_dir)
        self.stage_map = os.path.join(self.state_dir, "staging", "map")
        self.stage_bin = os.path.join(self.state_dir, "staging", "beammp")
        self.backup_map = os.path.join(self.state_dir, "backup", "map")
        self.status_path = os.path.join(self.state_dir, "status.json")
        self.journal_path = os.path.join(self.state_dir, "apply_journal.json")
        for d in (self.stage_map, self.stage_bin, self.backup_map):
            os.makedirs(d, exist_ok=True)
        self.status = self._load_status()

    # -- status
    def _load_status(self) -> dict:
        try:
            with open(self.status_path, encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return {}

    def save(self) -> None:
        self.status["script_version"] = SCRIPT_VERSION
        if not self.dry:
            write_json_atomic(self.status_path, self.status)

    def error(self, msg: str) -> None:
        log.error(msg)
        self.status["last_error"] = {"time": now_iso(), "message": msg}

    # -- installed state
    def installed_map_files(self) -> list:
        d = self.server.client_dir()
        if not os.path.isdir(d):
            return []
        return sorted(n for n in os.listdir(d) if fnmatch.fnmatch(n, MAP_GLOB))

    def installed_map_record(self, target) -> list:
        """The installed map as [{name,size,sha256}]; hashed once when status.json has no record."""
        files = self.installed_map_files()
        rec = self.status.get("map", {}).get("assets")
        d = self.server.client_dir()
        sizes = {n: os.path.getsize(os.path.join(d, n)) for n in files}
        if rec and sorted(a["name"] for a in rec) == files and all(sizes[a["name"]] == a["size"] for a in rec):
            return rec
        rec = []
        tnames = {a["name"]: a for a in (target or {}).get("assets", [])}
        for n in files:
            sha = None
            if n in tnames and tnames[n]["size"] == sizes[n] and tnames[n].get("sha256"):
                log.info("hashing the installed %s once", n)
                sha = sha256_file(os.path.join(d, n))
            rec.append({"name": n, "size": sizes[n], "sha256": sha})
        self.status.setdefault("map", {})["assets"] = rec
        return rec

    # -- map
    def check_map(self):
        """Returns the target map dict when an update is wanted (staged or not), else None."""
        if not self.cfg.get("update_map", True):
            return None
        rels = fetch_json(API + MAP_REPO + "/releases?per_page=100")
        target = pick_map_release(rels, self.cfg.get("channel", "stable"))
        if not target:
            raise UpdateError("no %s map release with magliaso_pura*.zip found" % self.cfg.get("channel"))
        self.status["latest_map"] = {"tag": target["tag"], "assets": [a["name"] for a in target["assets"]]}
        installed = self.installed_map_record(target)
        if map_fingerprint(installed) == map_fingerprint(target["assets"]):
            self.status.setdefault("map", {})["tag"] = target["tag"]
            return None
        fp = map_fingerprint(target["assets"])
        for key in ("failed", "hold"):
            if self.status.get(key, {}).get("map") == fp:
                log.info("map %s is marked %s, not applying (--release-hold clears it)", target["tag"], key)
                return None
        return target

    def stage_map_files(self, target) -> bool:
        names = {a["name"] for a in target["assets"]}
        for n in os.listdir(self.stage_map):
            base = n[:-5] if n.endswith(".part") else n[:-7] if n.endswith(".sha256") else n
            if base not in names:
                os.remove(os.path.join(self.stage_map, n))
        need = 0
        todo = []
        for a in target["assets"]:
            if self.staged_ok(a):
                continue
            part = os.path.join(self.stage_map, a["name"] + ".part")
            need += a["size"] - (os.path.getsize(part) if os.path.exists(part) else 0)
            todo.append(a)
        if not todo:
            return True
        margin = float(self.cfg.get("free_space_margin_gb", 2)) * 1e9
        free = shutil.disk_usage(self.stage_map).free
        if free < need + margin:
            raise UpdateError("not enough free space for map %s: need %.1f GB + %.1f GB margin, free %.1f GB"
                              % (target["tag"], need / 1e9, margin / 1e9, free / 1e9))
        if self.dry:
            log.info("dry run: would download %s", ", ".join(a["name"] for a in todo))
            return False
        for a in todo:
            dest = os.path.join(self.stage_map, a["name"])
            download(a["url"], dest, a["size"], a.get("sha256"))
            with open(dest + ".sha256", "w") as f:
                f.write((a.get("sha256") or sha256_file(dest)) + "\n")
        return True

    def staged_ok(self, a) -> bool:
        p = os.path.join(self.stage_map, a["name"])
        try:
            if os.path.getsize(p) != a["size"]:
                return False
            with open(p + ".sha256") as f:
                got = f.read().strip()
        except OSError:
            return False
        return not a.get("sha256") or got == a["sha256"]

    # -- beammp
    def check_beammp(self):
        if not self.cfg.get("update_beammp", True):
            return None
        rel = fetch_json(API + BEAMMP_REPO + "/releases/latest")
        tag = rel.get("tag_name", "")
        latest = parse_version(tag)
        cur = self.server.binary_version()
        if not cur:
            state, info = self.server.query()
            cur = parse_version(info.get("version", "")) if state == "ok" else None
        if not cur:
            raise UpdateError("cannot tell the version of %s (--version failed, no info reply): "
                              "check server_binary in beammp_update.json" % self.server.binary)
        self.status.setdefault("server", {}).update(
            {"version": ".".join(map(str, cur)) if cur else None, "binary": self.server.binary,
             "latest": tag})
        if not latest or cur >= latest:
            return None
        for key in ("failed", "hold"):
            if self.status.get(key, {}).get("beammp") == tag:
                log.info("BeamMP %s is marked %s, not applying", tag, key)
                return None
        names = [a["name"] for a in rel.get("assets", [])]
        want = self.cfg.get("beammp_asset", "auto")
        if want and want != "auto":
            name, why = (want, "from beammp_update.json") if want in names else (None, "%s not in %s" % (want, tag))
        else:
            name, why = pick_beammp_asset(names, os_release(), platform.machine())
        if not name:
            raise UpdateError("BeamMP %s: %s" % (tag, why))
        log.info("BeamMP %s: asset %s (%s)", tag, name, why)
        a = next(x for x in rel["assets"] if x["name"] == name)
        self.status["server"]["asset"] = name
        return {"tag": tag, "version": latest, "name": name, "size": int(a["size"]), "sha256": asset_sha(a),
                "url": a["browser_download_url"]}

    def stage_beammp(self, t) -> str | None:
        dest = os.path.join(self.stage_bin, "%s-%s" % (t["name"], t["tag"]))
        for n in os.listdir(self.stage_bin):
            if not n.startswith(os.path.basename(dest)):
                os.remove(os.path.join(self.stage_bin, n))
        if not (os.path.exists(dest) and os.path.getsize(dest) == t["size"]):
            if self.dry:
                log.info("dry run: would download %s %s", t["name"], t["tag"])
                return None
            download(t["url"], dest, t["size"], t.get("sha256"))
        os.chmod(dest, 0o755)
        v = self.server.binary_version(dest)
        if v != t["version"]:
            self.status.setdefault("failed", {})["beammp"] = t["tag"]
            raise UpdateError("staged %s does not run (--version gave %s; missing libraries such as "
                              "liblua5.3?)" % (t["name"], v))
        return dest

    # -- apply
    def journal(self, data) -> None:
        write_json_atomic(self.journal_path, data)

    def timeout(self, extra: float = 0) -> float:
        return float(self.cfg.get("verify_timeout_s", 180)) + extra

    def stop_server(self, why: str) -> None:
        """Every stop goes through here: the mark is saved before the stop, so a crash of this script after
        it is healed at the next run (the server is started again)."""
        self.status["stopped_by_updater"] = {"time": now_iso(), "why": why}
        self.save()
        self.server.stop()

    def start_verified(self, timeout: float, expect_mods=(), expect_version=None) -> bool:
        self.server.start()
        ok = self.server.wait_up(timeout, expect_mods, expect_version)
        if ok:
            self.status.pop("stopped_by_updater", None)
            self.save()
        return ok

    def ensure_running(self, why: str) -> None:
        """After a stop (finally): put back an unfinished swap and start the server when the updater stopped
        it and it has not been started and verified since. Never raises."""
        if "stopped_by_updater" not in self.status or self.dry:
            return
        try:
            if os.path.exists(self.journal_path):
                with open(self.journal_path, encoding="utf-8") as f:
                    self.undo(json.load(f))
                os.remove(self.journal_path)
            if self.server.pids() or self.server.query()[0] != "down":
                ok = self.server.wait_up(self.timeout())
                if ok:
                    self.status.pop("stopped_by_updater", None)
            else:
                log.warning("the server stopped by the updater is not running (%s): starting it", why)
                ok = self.start_verified(self.timeout(float(self.cfg.get("verify_extra_s_new_map", 600))))
                self.mark_restart("started again after: " + why)
            if not ok:
                self.error("the server does not answer after %s: the next run starts it again if it is down"
                           % why)
        except Exception as e:  # noqa: BLE001 - this is the last line of defence
            self.error("could not start the server again after %s: %r" % (why, e))
        self.save()

    def heal_stopped(self) -> None:
        """At the start of a run: the updater stopped the server earlier and did not see it come back."""
        mark = self.status.get("stopped_by_updater")
        if not mark:
            return
        if self.server.pids() or self.server.query()[0] != "down":
            log.info("the server stopped by the updater (%s) runs again", mark.get("time"))
            self.status.pop("stopped_by_updater", None)
            return
        if self.dry:
            log.info("dry run: the updater stopped the server (%s) and it is down: would start it", mark)
            return
        self.ensure_running("an earlier run (%s)" % mark.get("why"))

    def server_empty(self):
        """(True, why) only when nobody can be on the server: 0 players on two info replies empty_recheck_s
        apart (the reply is the last heartbeat, up to ~30 s old) and no TCP connection from another host
        on the server port, before and after the wait."""
        wait = float(self.cfg.get("empty_recheck_s", 35))
        for i in range(2):
            if i:
                time.sleep(wait)
            state, info = self.server.query()
            players = player_count(info) if state == "ok" else None
            self.status["players"] = {"time": now_iso(), "state": state, "players": players}
            if state != "ok":
                return False, ("the server gives no player count (InformationPacket = false?)" if state == "empty"
                               else "the server does not answer")
            if players != 0:
                return False, ("%s players online" % players if players is not None else
                               "the info reply has no player count")
            conns = self.server.remote_connections()
            if conns:
                return False, "0 players in the info reply, but %d TCP connection(s) from other hosts on port %d" % (
                    len(conns), self.server.port())
        return True, "empty"

    def apply_map(self, target) -> bool:
        client = self.server.client_dir()
        old = self.installed_map_files()
        new = [a["name"] for a in target["assets"]]
        j = {"kind": "map", "time": now_iso(), "old": old, "new": new, "moved_old": [], "moved_new": []}
        self.journal(j)
        try:
            if old:
                for n in os.listdir(self.backup_map):
                    os.remove(os.path.join(self.backup_map, n))
            for n in old:
                move(os.path.join(client, n), os.path.join(self.backup_map, n))
                j["moved_old"].append(n)
                self.journal(j)
            for n in new:
                move(os.path.join(self.stage_map, n), os.path.join(client, n))
                j["moved_new"].append(n)
                self.journal(j)
                try:
                    os.remove(os.path.join(self.stage_map, n + ".sha256"))
                except OSError:
                    pass
            if self.cfg.get("enforce_map"):
                self.fix_map_setting()
        except (OSError, UpdateError) as e:
            self.error("map swap failed: %s" % e)
            self.undo_map(j)
            os.remove(self.journal_path)
            return False
        extra = float(self.cfg.get("verify_extra_s_new_map", 600))
        return self._start_verify(j, extra, expect_mods=new)

    def fix_map_setting(self) -> None:
        changed, old = ensure_map_setting(self.server.config_path)
        if changed:
            self.status["config_map_changed"] = {"time": now_iso(), "old": old, "new": MAP_INFO}

    def undo_map(self, j) -> None:
        """Put the old zips back. Also removes what a cut-off move left: a new zip that is in Resources/Client
        but not recorded as moved (all old zips are moved out before the first new one moves in), and
        temp copies of a move across file systems."""
        client = self.server.client_dir()
        old = j.get("old", [])
        moved_new = j.get("moved_new", [])
        for n in moved_new:
            p = os.path.join(client, n)
            if os.path.exists(p):
                move(p, os.path.join(self.stage_map, n))
                with open(os.path.join(self.stage_map, n + ".sha256"), "w") as f:
                    f.write("rolled-back\n")
        all_old_out = sorted(j.get("moved_old", [])) == sorted(old)
        for n in j.get("new", []):
            for p in (os.path.join(client, n + MOVE_TMP), os.path.join(self.stage_map, n + MOVE_TMP)):
                if os.path.exists(p):
                    os.remove(p)
            p = os.path.join(client, n)
            if all_old_out and n not in moved_new and os.path.exists(p):
                log.warning("removing the partly moved %s from %s", n, client)
                os.remove(p)
        for n in old:
            tmp = os.path.join(client, n + MOVE_TMP)
            if os.path.exists(tmp):
                os.remove(tmp)
            if n in j.get("moved_old", []):
                p = os.path.join(self.backup_map, n)
                if os.path.exists(p):
                    move(p, os.path.join(client, n))
            else:
                bp = os.path.join(self.backup_map, n + MOVE_TMP)
                if os.path.exists(bp):
                    os.remove(bp)

    def apply_beammp(self, t, staged: str) -> bool:
        b = self.server.binary
        j = {"kind": "beammp", "time": now_iso(), "tag": t["tag"], "swapped": False}
        self.journal(j)
        try:
            if os.path.exists(b + ".old"):
                os.remove(b + ".old")
            tmp = b + ".new"
            shutil.copy2(staged, tmp)
            os.chmod(tmp, 0o755)
            os.replace(b, b + ".old")
            j["swapped"] = True
            self.journal(j)
            os.replace(tmp, b)
        except OSError as e:
            self.error("binary swap failed: %s" % e)
            self.undo_beammp(j)
            os.remove(self.journal_path)
            return False
        return self._start_verify(j, 0, expect_version=t["version"])

    def undo_beammp(self, j) -> None:
        b = self.server.binary
        if j.get("swapped") and os.path.exists(b + ".old"):
            os.replace(b + ".old", b)
        if os.path.exists(b + ".new"):
            os.remove(b + ".new")

    def undo(self, j) -> None:
        (self.undo_map if j.get("kind") == "map" else self.undo_beammp)(j)

    def _start_verify(self, j, extra: float, expect_mods=(), expect_version=None) -> bool:
        timeout = self.timeout(extra)
        try:
            ok = self.start_verified(timeout, expect_mods, expect_version)
        except (OSError, UpdateError, subprocess.SubprocessError) as e:
            log.error("start failed: %s", e)
            ok = False
        if ok:
            os.remove(self.journal_path)
            self.mark_restart("update " + j["kind"])
            return True
        self.error("%s update: the server did not answer within %ds, rolling back" % (j["kind"], timeout))
        try:
            self.stop_server("rollback of a failed %s update" % j["kind"])
        except (OSError, UpdateError, subprocess.SubprocessError) as e:
            log.error("stop after the failed start: %s", e)
        self.undo(j)
        os.remove(self.journal_path)
        if self.start_verified(self.timeout(float(self.cfg.get("verify_extra_s_new_map", 600)))):
            log.info("rollback done, the server answers again")
        else:
            self.error("rollback done but the server does not answer: look at it by hand")
        self.mark_restart("rollback after a failed %s update" % j["kind"])
        return False

    def mark_restart(self, why: str) -> None:
        self.status["last_restart"] = {"time": now_iso(), "epoch": int(time.time()), "reason": why}

    def recover_journal(self) -> bool:
        """Put back an apply that was cut off (apply_journal.json). False when it has to wait (players on a
        server that runs), True when there was nothing to do or it is done."""
        if not os.path.exists(self.journal_path):
            return True
        with open(self.journal_path, encoding="utf-8") as f:
            j = json.load(f)
        why = "an earlier %s update was interrupted (%s)" % (j["kind"], j["time"])
        if self.server.pids() or self.server.query()[0] != "down":
            empty, reason = self.server_empty()
            if not empty:
                self.error("%s; the server runs and is not empty (%s): the old files are put back when it is"
                           % (why, reason))
                return False
        self.error(why + ": putting the old files back")
        if self.dry:
            return False
        try:
            if self.server.pids() or self.server.query()[0] != "down":
                self.stop_server("recovery of an interrupted update")
            else:
                self.status["stopped_by_updater"] = {"time": now_iso(), "why": "recovery (it was down)"}
            self.undo(j)
            os.remove(self.journal_path)
            self.start_verified(self.timeout(float(self.cfg.get("verify_extra_s_new_map", 600))))
            self.mark_restart("recovery of an interrupted update")
        finally:
            self.ensure_running("the recovery of an interrupted update")
        return True

    # -- main steps
    def run(self) -> int:
        self.status["last_check"] = now_iso()
        if not self.recover_journal():
            self.save()
            return 1
        self.heal_stopped()
        rc = 0
        map_t = bin_t = None
        map_ready = bin_staged = None
        try:
            map_t = self.check_map()
            if map_t:
                map_ready = self.stage_map_files(map_t)
        except (OSError, ValueError, urllib.error.URLError, UpdateError) as e:
            self.error("map check: %s" % e)
            rc = 1
        try:
            bin_t = self.check_beammp()
            if bin_t:
                bin_staged = self.stage_beammp(bin_t)
        except (OSError, ValueError, urllib.error.URLError, UpdateError, StopIteration) as e:
            self.error("BeamMP check: %s" % e)
            rc = 1
        cfg_fix = False
        try:
            current_map = self.server.settings().get("Map")
            self.status["config_map"] = current_map
            cfg_fix = bool(self.cfg.get("enforce_map")) and current_map != MAP_INFO
        except OSError:
            pass
        self.status["pending"] = {
            "map": map_t["tag"] if map_t else None, "map_staged": bool(map_ready),
            "beammp": bin_t["tag"] if bin_t else None, "beammp_staged": bool(bin_staged),
            "config_map_fix": cfg_fix}

        restart_due = False
        hours = float(self.cfg.get("force_restart_after_hours", 0) or 0)
        last = self.status.get("last_restart", {}).get("epoch", 0)
        if hours > 0 and time.time() - last > hours * 3600:
            restart_due = True
        if not (map_ready or bin_staged or cfg_fix or restart_due or self.force):
            log.info("nothing to apply (map %s, BeamMP %s)", self.status.get("map", {}).get("tag"),
                     self.status.get("server", {}).get("version"))
            self.save()
            return rc

        state, info = self.server.query()
        if state == "down":
            self.status["players"] = {"time": now_iso(), "state": state, "players": None}
            log.warning("the server does not answer on port %d: staged updates wait for it", self.server.port())
            self.save()
            return rc
        if self.dry:
            log.info("dry run: players %s; would apply (at 0 players) map=%s beammp=%s config_fix=%s "
                     "restart_due=%s", player_count(info) if state == "ok" else state, bool(map_ready),
                     bool(bin_staged), cfg_fix, restart_due)
            return rc
        if not self.force:
            empty, why = self.server_empty()
            if not empty:
                log.info("updates wait: %s", why)
                self.save()
                return rc

        try:
            rc = max(rc, self._apply(map_t, map_ready, bin_t, bin_staged, cfg_fix, restart_due))
        except (OSError, UpdateError, subprocess.SubprocessError) as e:
            self.error("apply: %s" % e)
            rc = 1
        self.save()
        return rc

    def _apply(self, map_t, map_ready, bin_t, bin_staged, cfg_fix, restart_due) -> int:
        rc = 0
        applied = False
        if map_ready:
            try:
                self.stop_server("map update " + map_t["tag"])
                ok = self.apply_map(map_t)
            finally:
                self.ensure_running("the map update")
            applied = True
            if ok:
                self.status["map"] = {"tag": map_t["tag"], "installed_at": now_iso(),
                                      "assets": [{k: a[k] for k in ("name", "size", "sha256")}
                                                 for a in map_t["assets"]]}
                self.status.get("hold", {}).pop("map", None)
                log.info("map %s installed", map_t["tag"])
                self.status.get("pending", {}).update({"map": None, "map_staged": False})
            else:
                self.status.setdefault("failed", {})["map"] = map_fingerprint(map_t["assets"])
                rc = 1
            self.save()
        if bin_staged:
            empty, why = (True, "forced") if self.force else self.server_empty()
            if not empty:
                log.info("BeamMP-Server update waits: %s", why)
            else:
                try:
                    self.stop_server("BeamMP-Server update " + bin_t["tag"])
                    ok = self.apply_beammp(bin_t, bin_staged)
                finally:
                    self.ensure_running("the BeamMP-Server update")
                applied = True
                if ok:
                    self.status["server"]["version"] = ".".join(map(str, bin_t["version"]))
                    os.remove(bin_staged)
                    log.info("BeamMP-Server %s installed", bin_t["tag"])
                    self.status.get("pending", {}).update({"beammp": None, "beammp_staged": False})
                else:
                    self.status.setdefault("failed", {})["beammp"] = bin_t["tag"]
                    rc = 1
                self.save()
        if not applied and (cfg_fix or restart_due or self.force):
            why = "config fix" if cfg_fix else "forced" if self.force else "periodic restart"
            try:
                self.stop_server(why)
                if cfg_fix:
                    self.fix_map_setting()
                ok = self.start_verified(self.timeout())
                self.mark_restart(why)
            finally:
                self.ensure_running("the restart (%s)" % why)
            if not ok:
                self.error("the server does not answer after the restart")
                rc = 1
        return rc

    def rollback(self) -> int:
        """Put back the previous map (backup/map) and binary (.old); hold the rolled-back versions."""
        client = self.server.client_dir()
        backup = sorted(os.listdir(self.backup_map))
        has_bin = os.path.exists(self.server.binary + ".old")
        if not backup and not has_bin:
            log.error("nothing to roll back to (no backup/map files, no %s.old)", self.server.binary)
            return 1
        ok = False
        try:
            self.stop_server("manual rollback")
            hold = {}
            if backup:
                cur = self.installed_map_record(None)
                hold["map"] = map_fingerprint(cur)
                aside = os.path.join(self.state_dir, "rolled_back")
                os.makedirs(aside, exist_ok=True)
                for n in os.listdir(aside):
                    os.remove(os.path.join(aside, n))
                for n in self.installed_map_files():
                    move(os.path.join(client, n), os.path.join(aside, n))
                for n in backup:
                    move(os.path.join(self.backup_map, n), os.path.join(client, n))
                self.status["map"] = {"tag": "rolled back", "installed_at": now_iso(), "assets": []}
                log.info("map rolled back to %s (the newer zips are in %s)", backup, aside)
            if has_bin:
                hold["beammp"] = self.status.get("server", {}).get("latest")
                os.replace(self.server.binary, self.server.binary + ".rolled_back")
                os.replace(self.server.binary + ".old", self.server.binary)
                log.info("BeamMP-Server binary rolled back")
            self.status["hold"] = hold
            ok = self.start_verified(self.timeout(float(self.cfg.get("verify_extra_s_new_map", 600))))
            self.mark_restart("manual rollback")
        finally:
            self.ensure_running("the manual rollback")
        if not ok:
            self.error("rollback: the server does not answer")
        self.save()
        return 0 if ok else 1

    def self_update(self) -> None:
        self_update(self.cfg, self.script, self)


def self_update(cfg: dict, script: str, up=None) -> None:
    """Replace this script with the copy on the configured branch when that copy differs, carries
    SCRIPT_ID, compiles and runs `--help`. Runs after every timer run, also a failed one. Never raises."""
    if not cfg.get("self_update", True):
        return
    branch = cfg.get("self_update_branch") or "main"
    if branch != "main" and not cfg.get("self_update_url") and cfg.get("_config_path"):
        follow_main(cfg)
        branch = cfg.get("self_update_branch") or "main"
    url = cfg.get("self_update_url") or SELF_URL.format(branch=urllib.parse.quote(branch, safe="/"))
    tmp = script + ".new"
    try:
        new = fetch_bytes(url)
        with open(script, "rb") as f:
            if f.read() == new:
                return
        if SCRIPT_ID.encode() not in new:
            log.warning("self-update: the file on %s is not this updater, ignored", branch)
            return
        with open(tmp, "wb") as f:
            f.write(new)
        with tempfile.TemporaryDirectory() as d:
            py_compile.compile(tmp, cfile=os.path.join(d, "x.pyc"), doraise=True)
            p = subprocess.run([sys.executable, "-I", tmp, "--help"], cwd=d, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, timeout=60)
        if p.returncode != 0:
            raise UpdateError("`--help` of the new file exits %d: %s"
                              % (p.returncode, p.stdout.decode("utf-8", "replace")[-300:]))
        os.chmod(tmp, os.stat(script).st_mode & 0o777)
        os.replace(tmp, script)
    except py_compile.PyCompileError as e:
        log.warning("self-update: the new file does not compile, kept the current one (%s)", e.msg[:200])
        return
    except Exception as e:  # noqa: BLE001 - network, IncompleteRead, disk: never break the run for this
        log.warning("self-update from %s failed, kept the current file: %r", branch, e)
        return
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass
    log.info("self-update: replaced %s with the %s branch copy (used from the next run)", script, branch)
    if up is not None:
        up.status["self_update"] = {"time": now_iso(), "branch": branch,
                                    "sha256": hashlib.sha256(new).hexdigest()}
        up.save()


# ----------------------------------------------------------------------------------------------- main

def follow_main(cfg: dict) -> None:
    """Installed from a work branch before its PR merged: once main has this updater, switch the config's
    self_update_branch to main for good, so later fixes come from main. Never raises."""
    path = cfg["_config_path"]
    try:
        if SCRIPT_ID.encode() not in fetch_bytes(SELF_URL.format(branch="main")):
            return
        with open(path, encoding="utf-8") as f:
            raw = json.load(f)
        old = raw.get("self_update_branch")
        raw["self_update_branch"] = "main"
        tmp = path + ".new"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(raw, f, indent=2)
            f.write("\n")
        os.chmod(tmp, os.stat(path).st_mode & 0o777)
        os.replace(tmp, path)
        cfg["self_update_branch"] = "main"
        log.info("self-update: main has the updater now, switched from %s to main", old)
    except Exception as e:  # noqa: BLE001 - main not merged yet (404) or no network: keep the branch
        log.debug("self-update: main not usable yet (%r)", e)


def load_config(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        cfg = deep_merge(DEFAULTS, json.load(f))
    if not cfg.get("server_dir"):
        raise SystemExit("beammp_update.json: server_dir is empty")
    return cfg


def setup_logging(state_dir: str, verbose: bool) -> None:
    log.setLevel(logging.DEBUG if verbose else logging.INFO)
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    fh = logging.handlers.RotatingFileHandler(os.path.join(state_dir, "beammp_update.log"),
                                              maxBytes=1_000_000, backupCount=3)
    fh.setFormatter(fmt)
    sh = logging.StreamHandler(sys.stderr)
    sh.setFormatter(logging.Formatter("%(levelname)s %(message)s"))
    log.handlers[:] = [fh, sh]


def main(argv=None) -> int:
    here = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="MagliasinaNG BeamMP server updater (" + SCRIPT_ID + ")")
    ap.add_argument("--config", default=os.path.join(here, "beammp_update.json"))
    ap.add_argument("--once", action="store_true", help="one check-download-apply run (the default)")
    ap.add_argument("--dry-run", action="store_true", help="check only: no downloads, no changes")
    ap.add_argument("--status", action="store_true", help="print status.json and ask the server for players")
    ap.add_argument("--force-restart", action="store_true",
                    help="apply staged updates (or just restart) even with players online")
    ap.add_argument("--rollback", action="store_true", help="put back the previous map and binary")
    ap.add_argument("--release-hold", action="store_true",
                    help="forget versions marked failed or held after a rollback")
    ap.add_argument("--no-self-update", action="store_true")
    ap.add_argument("-v", "--verbose", action="store_true")
    a = ap.parse_args(argv)

    cfg = load_config(a.config)
    cfg["_config_path"] = os.path.abspath(a.config)
    state_dir = os.path.abspath(cfg.get("state_dir") or here)
    os.makedirs(state_dir, exist_ok=True)
    setup_logging(state_dir, a.verbose)
    lock = open(os.path.join(state_dir, "beammp_update.lock"), "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        log.info("another run is in progress, exiting")
        return 0
    if a.no_self_update:
        cfg["self_update"] = False
    script = os.path.abspath(__file__)
    timer_run = not (a.status or a.release_hold or a.rollback or a.dry_run)
    up = None
    try:
        up = Updater(cfg, script, dry_run=a.dry_run, force=a.force_restart)
        if a.status:
            state, info = up.server.query()
            st = dict(up.status)
            st["live"] = {"state": state, "players": player_count(info) if info else None,
                          "version": (info or {}).get("version"), "modlist": (info or {}).get("modlist"),
                          "remote_tcp_connections": len(up.server.remote_connections()),
                          "method": up.server.method()}
            print(json.dumps(st, indent=2, sort_keys=True))
            return 0
        if a.release_hold:
            up.status.pop("hold", None)
            up.status.pop("failed", None)
            up.save()
            log.info("holds and failure marks cleared")
            return 0
        if a.rollback:
            return up.rollback()
        log.info("%s %s: check (channel %s)", SCRIPT_ID, SCRIPT_VERSION, cfg.get("channel"))
        try:
            return up.run()
        except Exception as e:  # keep the status file honest about crashes
            up.error("run failed: %r" % e)
            up.save()
            raise
    finally:
        if timer_run:  # also after a crash: a fix pushed to GitHub reaches a broken updater
            self_update(cfg, script, up)

if __name__ == "__main__":
    sys.exit(main())
