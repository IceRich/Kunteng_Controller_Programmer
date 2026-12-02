#!/usr/bin/env python3
"""
OSEC Web Configurator for BMSBattery S-Series Controller Firmware.
Zero external dependencies (Python 3 standard library only).
"""

import json
import os
import re
import subprocess
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT_DIR = Path(__file__).resolve().parent
CONFIG_H_PATH = ROOT_DIR / "include" / "config.h"
PROVEN_DIR = ROOT_DIR / "configs" / "proven"
EXPERIMENTAL_DIR = ROOT_DIR / "configs" / "experimental"
WEBUI_DIR = ROOT_DIR / "webui"

DEFAULT_CONFIG = {
    "NUMBER_OF_PAS_MAGS": 12,
    "limit": 25,
    "timeout": 3125,
    "wheel_circumference": 2000,
    "limit_without_pas": 6,
    "ADC_THROTTLE_MIN_VALUE": 43,
    "ADC_THROTTLE_MAX_VALUE": 182,
    "BATTERY_VOLTAGE_MIN_VALUE": 90,
    "BATTERY_VOLTAGE_MAX_VALUE": 165,
    "ADC_BATTERY_VOLTAGE_K": 67,
    "BATTERY_CURRENT_MAX_VALUE": 66,
    "PHASE_CURRENT_MAX_VALUE": 350,
    "REGEN_CURRENT_MAX_VALUE": 0,
    "current_cal_a": 46,
    "MOTOR_ROTOR_DELTA_PHASE_ANGLE_RIGHT": 238,
    "CORRECTION_AT_ANGLE": 127,
    "ANGLE_4_0": 1,
    "ANGLE_6_60": 43,
    "ANGLE_2_120": 86,
    "ANGLE_3_180": 128,
    "ANGLE_1_240": 171,
    "ANGLE_5_300": 213,
    "LEVEL_1": 20,
    "LEVEL_2": 40,
    "LEVEL_3": 60,
    "LEVEL_4": 80,
    "LEVEL_5": 100,
    "MORSE_TIME_1": 50,
    "MORSE_TIME_2": 50,
    "MORSE_TIME_3": 50,
    "RAMP_START": 64000,
    "RAMP_END": 1500,
    "P_FACTOR": 0.5,
    "I_FACTOR": 0.2,
    "GEAR_RATIO": 1,
    "PAS_THRESHOLD": 1.9,
    "limit_with_throttle_override": 35,
    "TQS_CALIB": 0.0,
    "ACA": 128,
    "ACA_EXPERIMENTAL": 128,
    "display_type": "none",
    "reset_eeprom": True,
}


def _to_int(val, default):
    try:
        return int(str(val).strip().rstrip("LlUu"))
    except (ValueError, TypeError):
        return default


def _to_float(val, default):
    try:
        return float(str(val).strip())
    except (ValueError, TypeError):
        return default


def _to_bool(val):
    return str(val).strip().lower() == "true"


def parse_config_h(path: Path) -> dict:
    cfg = dict(DEFAULT_CONFIG)
    if not path.exists():
        return cfg

    text = path.read_text(encoding="utf-8", errors="replace")
    defines = {}
    for line in text.splitlines():
        m = re.match(r"^\s*#define\s+(\w+)(?:\s+([^/\r\n]+))?", line)
        if m:
            defines[m.group(1)] = (m.group(2) or "").strip()

    int_keys = [
        "NUMBER_OF_PAS_MAGS", "limit", "timeout", "wheel_circumference",
        "limit_without_pas", "ADC_THROTTLE_MIN_VALUE", "ADC_THROTTLE_MAX_VALUE",
        "BATTERY_VOLTAGE_MIN_VALUE", "BATTERY_VOLTAGE_MAX_VALUE", "ADC_BATTERY_VOLTAGE_K",
        "BATTERY_CURRENT_MAX_VALUE", "PHASE_CURRENT_MAX_VALUE", "REGEN_CURRENT_MAX_VALUE",
        "current_cal_a", "MOTOR_ROTOR_DELTA_PHASE_ANGLE_RIGHT", "CORRECTION_AT_ANGLE",
        "ANGLE_4_0", "ANGLE_6_60", "ANGLE_2_120", "ANGLE_3_180", "ANGLE_1_240", "ANGLE_5_300",
        "LEVEL_1", "LEVEL_2", "LEVEL_3", "LEVEL_4", "LEVEL_5",
        "MORSE_TIME_1", "MORSE_TIME_2", "MORSE_TIME_3",
        "RAMP_START", "RAMP_END", "GEAR_RATIO", "limit_with_throttle_override",
        "ACA", "ACA_EXPERIMENTAL",
    ]
    float_keys = ["P_FACTOR", "I_FACTOR", "PAS_THRESHOLD", "TQS_CALIB"]

    for k in int_keys:
        if k in defines:
            cfg[k] = _to_int(defines[k], cfg[k])
    for k in float_keys:
        if k in defines:
            cfg[k] = _to_float(defines[k], cfg[k])

    if "DISPLAY_TYPE_KT_LCD3" in defines:
        cfg["display_type"] = "kt_lcd3"
    elif "DISPLAY_TYPE_KINGMETER" in defines or "DISPLAY_TYPE_KINGMETER_618U" in defines:
        cfg["display_type"] = "kingmeter"
    elif "BLUOSEC" in defines:
        cfg["display_type"] = "bluosec"
    elif "DIAGNOSTICS" in defines:
        cfg["display_type"] = "diagnostics"
    else:
        cfg["display_type"] = "none"

    cfg["reset_eeprom"] = "EEPROM_NOINIT" not in defines
    return cfg


def parse_ini_file(path: Path) -> dict:
    """Parse legacy OSEC .ini files (line-order format from OSEC.java)."""
    cfg = dict(DEFAULT_CONFIG)
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()

    def get(idx, default=""):
        return lines[idx].strip() if idx < len(lines) else default

    cfg["NUMBER_OF_PAS_MAGS"] = _to_int(get(0), cfg["NUMBER_OF_PAS_MAGS"])
    cfg["limit"] = _to_int(get(1), cfg["limit"])
    cfg["timeout"] = _to_int(get(2), cfg["timeout"])
    cfg["wheel_circumference"] = _to_int(get(3), cfg["wheel_circumference"])
    cfg["limit_without_pas"] = _to_int(get(4), 6)
    cfg["ADC_THROTTLE_MIN_VALUE"] = _to_int(get(5), cfg["ADC_THROTTLE_MIN_VALUE"])
    cfg["ADC_THROTTLE_MAX_VALUE"] = _to_int(get(6), cfg["ADC_THROTTLE_MAX_VALUE"])
    cfg["BATTERY_VOLTAGE_MIN_VALUE"] = _to_int(get(7), cfg["BATTERY_VOLTAGE_MIN_VALUE"])
    cfg["BATTERY_CURRENT_MAX_VALUE"] = _to_int(get(8), cfg["BATTERY_CURRENT_MAX_VALUE"])
    cfg["PHASE_CURRENT_MAX_VALUE"] = _to_int(get(9), cfg["PHASE_CURRENT_MAX_VALUE"])
    cfg["REGEN_CURRENT_MAX_VALUE"] = _to_int(get(10), cfg["REGEN_CURRENT_MAX_VALUE"])
    cfg["MOTOR_ROTOR_DELTA_PHASE_ANGLE_RIGHT"] = _to_int(get(11), cfg["MOTOR_ROTOR_DELTA_PHASE_ANGLE_RIGHT"])
    cfg["current_cal_a"] = _to_int(get(12), cfg["current_cal_a"])
    cfg["LEVEL_1"] = _to_int(get(15), cfg["LEVEL_1"])
    cfg["LEVEL_2"] = _to_int(get(16), cfg["LEVEL_2"])
    cfg["LEVEL_3"] = _to_int(get(17), cfg["LEVEL_3"])
    cfg["LEVEL_4"] = _to_int(get(18), cfg["LEVEL_4"])
    cfg["LEVEL_5"] = _to_int(get(19), cfg["LEVEL_5"])
    cfg["MORSE_TIME_1"] = _to_int(get(20), cfg["MORSE_TIME_1"])
    cfg["MORSE_TIME_2"] = _to_int(get(21), cfg["MORSE_TIME_2"])
    cfg["MORSE_TIME_3"] = _to_int(get(22), cfg["MORSE_TIME_3"])
    cfg["RAMP_END"] = _to_int(get(23), cfg["RAMP_END"])
    cfg["P_FACTOR"] = _to_float(get(24), cfg["P_FACTOR"])
    cfg["I_FACTOR"] = _to_float(get(25), cfg["I_FACTOR"])
    cfg["GEAR_RATIO"] = _to_int(get(26), cfg["GEAR_RATIO"])
    cfg["PAS_THRESHOLD"] = _to_float(get(28), cfg["PAS_THRESHOLD"])
    cfg["RAMP_START"] = _to_int(get(30), cfg["RAMP_START"])
    cfg["limit_with_throttle_override"] = _to_int(get(31), 25)
    if get(32):
        cfg["CORRECTION_AT_ANGLE"] = _to_int(get(32), cfg["CORRECTION_AT_ANGLE"])

    if _to_bool(get(35)):
        cfg["display_type"] = "kt_lcd3"
    elif _to_bool(get(36)):
        cfg["display_type"] = "kingmeter"
    elif _to_bool(get(39)):
        cfg["display_type"] = "diagnostics"
    elif _to_bool(get(44)):
        cfg["display_type"] = "bluosec"
    else:
        cfg["display_type"] = "none"

    if get(40):
        cfg["ANGLE_4_0"] = _to_int(get(40), cfg["ANGLE_4_0"])
    if get(41):
        cfg["ANGLE_6_60"] = _to_int(get(41), cfg["ANGLE_6_60"])
    if get(42):
        cfg["ANGLE_2_120"] = _to_int(get(42), cfg["ANGLE_2_120"])
    if get(43):
        cfg["ANGLE_3_180"] = _to_int(get(43), cfg["ANGLE_3_180"])
    if get(46):
        cfg["ANGLE_1_240"] = _to_int(get(46), cfg["ANGLE_1_240"])
    if get(47):
        cfg["ANGLE_5_300"] = _to_int(get(47), cfg["ANGLE_5_300"])

    cfg["TQS_CALIB"] = _to_float(get(48), cfg["TQS_CALIB"])
    cfg["ACA"] = _to_int(get(49), cfg["ACA"]) | 128
    if get(50):
        cfg["ADC_BATTERY_VOLTAGE_K"] = _to_int(get(50), cfg["ADC_BATTERY_VOLTAGE_K"])
    cfg["ACA_EXPERIMENTAL"] = _to_int(get(51), cfg["ACA_EXPERIMENTAL"]) | 128
    if get(52):
        cfg["BATTERY_VOLTAGE_MAX_VALUE"] = _to_int(get(52), cfg["BATTERY_VOLTAGE_MAX_VALUE"])

    return cfg


def generate_config_h(cfg: dict) -> str:
    magic_byte = int(time.time() * 1000) % 256
    aca = _to_int(cfg.get("ACA", 128), 128) | 128
    aca_exp = _to_int(cfg.get("ACA_EXPERIMENTAL", 128), 128) | 128
    display = cfg.get("display_type", "none")

    lines = [
        "/*",
        " * config.h",
        " *",
        " * Automatically created by OSEC Web Configurator",
        " */",
        "",
        "#ifndef CONFIG_H_",
        "#define CONFIG_H_",
        "",
        f"#define NUMBER_OF_PAS_MAGS {_to_int(cfg.get('NUMBER_OF_PAS_MAGS'), 12)}",
        f"#define limit {_to_int(cfg.get('limit'), 25)}",
        f"#define timeout {_to_int(cfg.get('timeout'), 3125)}",
        f"#define wheel_circumference {_to_int(cfg.get('wheel_circumference'), 2000)}L",
        f"#define limit_without_pas {_to_int(cfg.get('limit_without_pas'), 6)}",
        f"#define ADC_THROTTLE_MIN_VALUE {_to_int(cfg.get('ADC_THROTTLE_MIN_VALUE'), 43)}",
        f"#define ADC_THROTTLE_MAX_VALUE {_to_int(cfg.get('ADC_THROTTLE_MAX_VALUE'), 182)}",
        f"#define BATTERY_VOLTAGE_MIN_VALUE {_to_int(cfg.get('BATTERY_VOLTAGE_MIN_VALUE'), 90)}",
        f"#define BATTERY_CURRENT_MAX_VALUE {_to_int(cfg.get('BATTERY_CURRENT_MAX_VALUE'), 66)}L",
        f"#define PHASE_CURRENT_MAX_VALUE {_to_int(cfg.get('PHASE_CURRENT_MAX_VALUE'), 350)}L",
        f"#define REGEN_CURRENT_MAX_VALUE {_to_int(cfg.get('REGEN_CURRENT_MAX_VALUE'), 0)}L",
        f"#define MOTOR_ROTOR_DELTA_PHASE_ANGLE_RIGHT {_to_int(cfg.get('MOTOR_ROTOR_DELTA_PHASE_ANGLE_RIGHT'), 238)}",
        f"#define current_cal_a {_to_int(cfg.get('current_cal_a'), 46)}",
        f"#define LEVEL_1 {_to_int(cfg.get('LEVEL_1'), 20)}",
        f"#define LEVEL_2 {_to_int(cfg.get('LEVEL_2'), 40)}",
        f"#define LEVEL_3 {_to_int(cfg.get('LEVEL_3'), 60)}",
        f"#define LEVEL_4 {_to_int(cfg.get('LEVEL_4'), 80)}",
        f"#define LEVEL_5 {_to_int(cfg.get('LEVEL_5'), 100)}",
        f"#define MORSE_TIME_1 {_to_int(cfg.get('MORSE_TIME_1'), 50)}",
        f"#define MORSE_TIME_2 {_to_int(cfg.get('MORSE_TIME_2'), 50)}",
        f"#define MORSE_TIME_3 {_to_int(cfg.get('MORSE_TIME_3'), 50)}",
        f"#define RAMP_END {_to_int(cfg.get('RAMP_END'), 1500)}",
        f"#define P_FACTOR {_to_float(cfg.get('P_FACTOR'), 0.5)}",
        f"#define I_FACTOR {_to_float(cfg.get('I_FACTOR'), 0.2)}",
        f"#define GEAR_RATIO {_to_int(cfg.get('GEAR_RATIO'), 1)}L",
        f"#define PAS_THRESHOLD {_to_float(cfg.get('PAS_THRESHOLD'), 1.9)}",
        f"#define RAMP_START {_to_int(cfg.get('RAMP_START'), 64000)}",
        f"#define limit_with_throttle_override {_to_int(cfg.get('limit_with_throttle_override'), 35)}",
        f"#define CORRECTION_AT_ANGLE {_to_int(cfg.get('CORRECTION_AT_ANGLE'), 127)}",
    ]

    if display == "kt_lcd3":
        lines.append("#define DISPLAY_TYPE_KT_LCD3")
    elif display == "kingmeter":
        lines.append("#define DISPLAY_TYPE_KINGMETER_618U (1<<4)")
        lines.append("#define DISPLAY_TYPE_KINGMETER (DISPLAY_TYPE_KINGMETER_618U|DISPLAY_TYPE_KINGMETER_901U)")
        lines.append("#define DISPLAY_TYPE DISPLAY_TYPE_KINGMETER")
    elif display == "diagnostics":
        lines.append("#define DIAGNOSTICS")

    lines.extend([
        f"#define ANGLE_4_0 {_to_int(cfg.get('ANGLE_4_0'), 1)}",
        f"#define ANGLE_6_60 {_to_int(cfg.get('ANGLE_6_60'), 43)}",
        f"#define ANGLE_2_120 {_to_int(cfg.get('ANGLE_2_120'), 86)}",
        f"#define ANGLE_3_180 {_to_int(cfg.get('ANGLE_3_180'), 128)}",
    ])

    if display == "bluosec":
        lines.append("#define BLUOSEC")

    lines.extend([
        f"#define ANGLE_1_240 {_to_int(cfg.get('ANGLE_1_240'), 171)}",
        f"#define ANGLE_5_300 {_to_int(cfg.get('ANGLE_5_300'), 213)}",
        f"#define TQS_CALIB {_to_float(cfg.get('TQS_CALIB'), 0.0)}",
        f"#define ACA {aca}",
    ])

    if not cfg.get("reset_eeprom", True):
        lines.append("#define EEPROM_NOINIT // eeprom will not be cleared")

    lines.extend([
        f"#define EEPROM_INIT_MAGIC_BYTE {magic_byte} // invalidates eeprom after flashing new config",
        f"#define ADC_BATTERY_VOLTAGE_K {_to_int(cfg.get('ADC_BATTERY_VOLTAGE_K'), 67)}",
        f"#define ACA_EXPERIMENTAL {aca_exp}",
        f"#define BATTERY_VOLTAGE_MAX_VALUE {_to_int(cfg.get('BATTERY_VOLTAGE_MAX_VALUE'), 165)}",
        "",
        "#endif /* CONFIG_H_ */",
        "",
    ])
    return "\n".join(lines)


def generate_ini_text(cfg: dict) -> str:
    aca = _to_int(cfg.get("ACA", 128), 128) | 128
    aca_exp = _to_int(cfg.get("ACA_EXPERIMENTAL", 128), 128) | 128
    display = cfg.get("display_type", "none")
    tq_enabled = bool(aca & 2048)

    lines = [
        str(_to_int(cfg.get("NUMBER_OF_PAS_MAGS"), 12)),
        str(_to_int(cfg.get("limit"), 25)),
        str(_to_int(cfg.get("timeout"), 3125)),
        str(_to_int(cfg.get("wheel_circumference"), 2000)),
        str(_to_int(cfg.get("limit_without_pas"), 6)),
        str(_to_int(cfg.get("ADC_THROTTLE_MIN_VALUE"), 43)),
        str(_to_int(cfg.get("ADC_THROTTLE_MAX_VALUE"), 182)),
        str(_to_int(cfg.get("BATTERY_VOLTAGE_MIN_VALUE"), 90)),
        str(_to_int(cfg.get("BATTERY_CURRENT_MAX_VALUE"), 66)),
        str(_to_int(cfg.get("PHASE_CURRENT_MAX_VALUE"), 350)),
        str(_to_int(cfg.get("REGEN_CURRENT_MAX_VALUE"), 0)),
        str(_to_int(cfg.get("MOTOR_ROTOR_DELTA_PHASE_ANGLE_RIGHT"), 238)),
        str(_to_int(cfg.get("current_cal_a"), 46)),
        "",
        "",
        str(_to_int(cfg.get("LEVEL_1"), 20)),
        str(_to_int(cfg.get("LEVEL_2"), 40)),
        str(_to_int(cfg.get("LEVEL_3"), 60)),
        str(_to_int(cfg.get("LEVEL_4"), 80)),
        str(_to_int(cfg.get("LEVEL_5"), 100)),
        str(_to_int(cfg.get("MORSE_TIME_1"), 50)),
        str(_to_int(cfg.get("MORSE_TIME_2"), 50)),
        str(_to_int(cfg.get("MORSE_TIME_3"), 50)),
        str(_to_int(cfg.get("RAMP_END"), 1500)),
        str(_to_float(cfg.get("P_FACTOR"), 0.5)),
        str(_to_float(cfg.get("I_FACTOR"), 0.2)),
        str(_to_int(cfg.get("GEAR_RATIO"), 1)),
        "",
        str(_to_float(cfg.get("PAS_THRESHOLD"), 1.9)),
        "true" if tq_enabled else "false",
        str(_to_int(cfg.get("RAMP_START"), 64000)),
        str(_to_int(cfg.get("limit_with_throttle_override"), 35)),
        str(_to_int(cfg.get("CORRECTION_AT_ANGLE"), 127)),
        "",
        "",
        "true" if display == "kt_lcd3" else "false",
        "true" if display == "kingmeter" else "false",
        "",
        "",
        "true" if display == "diagnostics" else "false",
        str(_to_int(cfg.get("ANGLE_4_0"), 1)),
        str(_to_int(cfg.get("ANGLE_6_60"), 43)),
        str(_to_int(cfg.get("ANGLE_2_120"), 86)),
        str(_to_int(cfg.get("ANGLE_3_180"), 128)),
        "true" if display == "bluosec" else "false",
        "true" if display == "none" else "false",
        str(_to_int(cfg.get("ANGLE_1_240"), 171)),
        str(_to_int(cfg.get("ANGLE_5_300"), 213)),
        str(_to_float(cfg.get("TQS_CALIB"), 0.0)),
        str(aca),
        str(_to_int(cfg.get("ADC_BATTERY_VOLTAGE_K"), 67)),
        str(aca_exp),
        str(_to_int(cfg.get("BATTERY_VOLTAGE_MAX_VALUE"), 165)),
    ]
    return "\n".join(lines) + "\n"


def list_profiles() -> dict:
    proven = sorted(f.name for f in PROVEN_DIR.glob("*.ini")) if PROVEN_DIR.exists() else []
    experimental = sorted((f.name for f in EXPERIMENTAL_DIR.glob("*.ini")), reverse=True) if EXPERIMENTAL_DIR.exists() else []
    return {"proven": proven, "experimental": experimental}


STM8S105_FLASH_BYTES = 32768  # 32 KB Flash on STM8S105x6


def parse_ihex_flash_bytes(hex_path: Path) -> dict:
    """Count exact programmed Flash bytes from an Intel HEX file."""
    if not hex_path.exists():
        return {"flash_bytes": 0, "flash_max": STM8S105_FLASH_BYTES, "flash_percent": 0.0}
    total = 0
    for line in hex_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = line.strip()
        if not line.startswith(":") or len(line) < 11:
            continue
        rec_type = int(line[7:9], 16)
        if rec_type == 0:  # Data record
            total += int(line[1:3], 16)
    pct = round((total / STM8S105_FLASH_BYTES) * 100.0, 1)
    return {"flash_bytes": total, "flash_max": STM8S105_FLASH_BYTES, "flash_percent": pct}


def run_make_target(target: str) -> dict:
    env = os.environ.copy()
    extra_paths = [
        r"C:\Program Files (x86)\SDCC\bin",
        r"C:\SDCC\usr\local\bin",
        r"C:\Program Files (x86)\STMicroelectronics\st_toolset\stvp",
        r"C:\Program Files\STMicroelectronics\st_toolset\stvp",
    ]
    env["PATH"] = env.get("PATH", "") + os.pathsep + os.pathsep.join(extra_paths)

    cmd = ["make", target] if target else ["make"]
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(ROOT_DIR),
            env=env,
            capture_output=True,
            text=True,
            timeout=120,
        )
        hex_path = ROOT_DIR / "build" / "firmware.hex"
        hex_size = hex_path.stat().st_size if hex_path.exists() else 0
        flash_info = parse_ihex_flash_bytes(hex_path)
        return {
            "ok": proc.returncode == 0,
            "returncode": proc.returncode,
            "stdout": proc.stdout,
            "stderr": proc.stderr,
            "hex_size": hex_size,
            **flash_info,
        }
    except Exception as exc:
        return {"ok": False, "returncode": -1, "stdout": "", "stderr": str(exc), "hex_size": 0, "flash_bytes": 0, "flash_max": STM8S105_FLASH_BYTES, "flash_percent": 0.0}


class ConfiguratorHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass  # keep console clean

    def _send_json(self, data, status=200):
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self):
        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length) if length > 0 else b"{}"
        return json.loads(raw.decode("utf-8"))

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path in ("/", "/index.html"):
            html = (WEBUI_DIR / "index.html").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html)))
            self.end_headers()
            self.wfile.write(html)
            return

        if parsed.path == "/api/config":
            self._send_json({
                "config": parse_config_h(CONFIG_H_PATH),
                "profiles": list_profiles(),
                "config_h_preview": CONFIG_H_PATH.read_text(encoding="utf-8", errors="replace") if CONFIG_H_PATH.exists() else "",
                "flash": parse_ihex_flash_bytes(ROOT_DIR / "build" / "firmware.hex"),
            })
            return

        if parsed.path == "/api/profile":
            qs = parse_qs(parsed.query)
            group = qs.get("group", [""])[0]
            name = qs.get("name", [""])[0]
            base = PROVEN_DIR if group == "proven" else EXPERIMENTAL_DIR
            target = (base / name).resolve()
            if not str(target).startswith(str(base.resolve())) or not target.exists():
                self._send_json({"error": "Profile not found"}, status=404)
                return
            self._send_json({"config": parse_ini_file(target), "name": name, "group": group})
            return

        self.send_error(404)

    def do_POST(self):
        parsed = urlparse(self.path)

        if parsed.path == "/api/save":
            data = self._read_json_body()
            cfg = data.get("config", {})
            profile_name = (data.get("profile_name") or "").strip()

            config_h_text = generate_config_h(cfg)
            CONFIG_H_PATH.write_text(config_h_text, encoding="utf-8")

            saved_profile = None
            if profile_name:
                safe_name = re.sub(r"[^a-zA-Z0-9._\-]", "_", profile_name)
                if not safe_name.endswith(".ini"):
                    safe_name += ".ini"
                EXPERIMENTAL_DIR.mkdir(parents=True, exist_ok=True)
                (EXPERIMENTAL_DIR / safe_name).write_text(generate_ini_text(cfg), encoding="utf-8")
                saved_profile = safe_name

            self._send_json({
                "ok": True,
                "config_h": config_h_text,
                "saved_profile": saved_profile,
                "profiles": list_profiles(),
            })
            return

        if parsed.path == "/api/preview":
            data = self._read_json_body()
            cfg = data.get("config", {})
            self._send_json({"config_h": generate_config_h(cfg)})
            return

        if parsed.path == "/api/build":
            data = self._read_json_body()
            if data.get("save_first") and data.get("config"):
                CONFIG_H_PATH.write_text(generate_config_h(data["config"]), encoding="utf-8")
            result = run_make_target("all")
            self._send_json(result)
            return

        if parsed.path == "/api/flash":
            result = run_make_target("flash")
            self._send_json(result)
            return

        if parsed.path == "/api/unlock":
            result = run_make_target("unlock")
            self._send_json(result)
            return

        if parsed.path == "/api/profile/delete":
            data = self._read_json_body()
            name = (data.get("name") or "").strip()
            target = (EXPERIMENTAL_DIR / name).resolve()
            if not name or not str(target).startswith(str(EXPERIMENTAL_DIR.resolve())) or not target.exists():
                self._send_json({"ok": False, "error": "Profil nicht gefunden (nur eigene/experimental Profile löschbar)."}, status=404)
                return
            target.unlink()
            self._send_json({"ok": True, "profiles": list_profiles()})
            return

        if parsed.path == "/api/profile/rename":
            data = self._read_json_body()
            old_name = (data.get("old_name") or "").strip()
            new_name = (data.get("new_name") or "").strip()
            src = (EXPERIMENTAL_DIR / old_name).resolve()
            if not old_name or not new_name or not str(src).startswith(str(EXPERIMENTAL_DIR.resolve())) or not src.exists():
                self._send_json({"ok": False, "error": "Profil nicht gefunden."}, status=404)
                return
            safe_new = re.sub(r"[^a-zA-Z0-9._\-]", "_", new_name)
            if not safe_new.endswith(".ini"):
                safe_new += ".ini"
            dst = (EXPERIMENTAL_DIR / safe_new).resolve()
            if not str(dst).startswith(str(EXPERIMENTAL_DIR.resolve())):
                self._send_json({"ok": False, "error": "Ungültiger Dateiname."}, status=400)
                return
            src.rename(dst)
            self._send_json({"ok": True, "new_name": safe_new, "profiles": list_profiles()})
            return

        self.send_error(404)


def main():
    port = int(os.environ.get("OSEC_PORT", "8765"))
    server = ThreadingHTTPServer(("127.0.0.1", port), ConfiguratorHandler)
    url = f"http://127.0.0.1:{port}"
    print(f"OSEC Web Configurator running at {url}")
    print("Press Ctrl+C to stop.")
    if "--no-browser" not in sys.argv:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
        server.server_close()


if __name__ == "__main__":
    main()
