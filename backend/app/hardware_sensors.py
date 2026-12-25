"""Read recent CPU and GPU package samples from a local LibreHardwareMonitor CSV."""
from __future__ import annotations

import csv
from datetime import datetime, timedelta
from math import isfinite
import os
from pathlib import Path
import stat
import sys


_MAX_LINE_BYTES = 65536
_MAX_SAMPLE_AGE = 12
_CPU_IDS = ("/intelcpu/", "/amdcpu/")
_GPU_IDS = ("/gpu-nvidia/", "/gpu-amd/", "/gpu-intel/")


def _sensor_value(ids, names, values, name, prefixes, kind, minimum, maximum):
    matches = [
        index for index, (sensor_id, sensor_name) in enumerate(zip(ids, names))
        if sensor_name == name and sensor_id.startswith(prefixes) and f"/{kind}/" in sensor_id
    ]
    if len(matches) != 1:
        return None
    try:
        value = float(values[matches[0]])
    except (ValueError, IndexError):
        return None
    return value if isfinite(value) and minimum <= value <= maximum else None


def _read_sample(path: Path, now: datetime) -> dict | None:
    try:
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or getattr(info, "st_file_attributes", 0) & 1024:
            return None
        with path.open("rb") as stream:
            header = [stream.readline(_MAX_LINE_BYTES + 1) for _ in range(2)]
            if any(len(line) > _MAX_LINE_BYTES or not line.endswith(b"\n") for line in header):
                return None
            first_row = stream.tell()
            start = max(first_row, info.st_size - _MAX_LINE_BYTES)
            stream.seek(start)
            tail = stream.read(_MAX_LINE_BYTES)
        # Ignore a truncated first line and any row the monitor is still writing.
        rows = tail.split(b"\n")[int(start > first_row):-1]
        if not rows:
            return None
        ids, names, values = csv.reader(
            [line.decode("utf-8-sig") for line in (*header, rows[-1])], strict=True
        )
        age = (now - datetime.strptime(values[0], "%m/%d/%Y %H:%M:%S")).total_seconds()
        if not 0 <= age <= _MAX_SAMPLE_AGE:
            return None
        cpu_temp = _sensor_value(ids, names, values, "CPU Package", _CPU_IDS, "temperature", 1, 125)
        cpu_watts = _sensor_value(ids, names, values, "CPU Package", _CPU_IDS, "power", 0, 1000)
        gpu_watts = _sensor_value(ids, names, values, "GPU Package", _GPU_IDS, "power", 0, 1500)
        return {"cpu_temp": cpu_temp, "cpu_watts": cpu_watts, "gpu_watts": gpu_watts}
    except (OSError, ValueError, IndexError, csv.Error):
        return None


def read_package_sensors() -> dict | None:
    if sys.platform != "win32":
        return None
    location = os.getenv("VALMARANA_SENSOR_LOG_DIR")
    local_app_data = os.getenv("LOCALAPPDATA")
    if location:
        root = Path(location)
    elif local_app_data:
        root = Path(local_app_data) / "GippittinoAgent" / "Hardware" / "LibreHardwareMonitor-0.9.6"
    else:
        return None
    now = datetime.now()
    for day in (now, now - timedelta(days=1)):
        if (sample := _read_sample(root / f"LibreHardwareMonitorLog-{day:%Y-%m-%d}.csv", now)) is not None:
            return sample
    return None
