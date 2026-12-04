import datetime
import json
import math
import random
import uuid
import xml.etree.ElementTree as ET
from xml.dom import minidom


ANOMALY_DESCRIPTIONS = {
    "clean": "Clean baseline load curve with realistic diurnal variation.",
    "outage_4hr": "4-hour outage (16 missing/zero intervals starting at 02:00 with status 401000).",
    "spike": "High usage spike (8x baseline peak) injected mid-day to trigger High Usage VEE checks.",
    "negative": "Negative consumption values injected to trigger Negative Usage / Reverse Flow VEE rules.",
    "missing_intervals": "Randomly drops ~15% of intervals to test gap detection and estimation.",
    "stale_read": "Freezes consumption at a constant non-zero reading for 6 consecutive hours."
}


def parse_dt(dt_str: str) -> datetime.datetime:
    dt_str = dt_str.strip()
    if dt_str.endswith("Z"):
        dt_str = dt_str[:-1]
    return datetime.datetime.fromisoformat(dt_str)


def format_mdm_dt(dt: datetime.datetime, tz_offset: str = "-07:00") -> str:
    return dt.strftime("%Y-%m-%d-%H.%M.%S") + tz_offset


def format_iso_dt(dt: datetime.datetime, tz_offset: str = "-07:00") -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%S") + tz_offset


def generate_imd_data(
    device_id: str = "MTR-10004592",
    measuring_component_id: str = "MC-8849201",
    meter_type: str = "interval",
    spi_minutes: int = 15,
    uom: str = "KWH",
    tou: str = "",
    start_dt_str: str = "2026-12-01T00:00:00",
    end_dt_str: str = "2026-12-02T00:00:00",
    anomaly: str = "clean",
    seed: int = 42,
    tz_offset: str = "-07:00",
    imd_bo: str = "D1-InitialLoadIMD"
) -> dict:
    rng = random.Random(seed)
    start_dt = parse_dt(start_dt_str)
    end_dt = parse_dt(end_dt_str)

    if end_dt <= start_dt:
        raise ValueError("End date/time must be strictly after start date/time.")

    imd_id = f"IMD-{uuid.uuid5(uuid.NAMESPACE_DNS, f'{device_id}-{start_dt_str}-{anomaly}').hex[:12].upper()}"
    readings = []

    if meter_type.lower() == "scalar":
        # Scalar read: start and end register readings
        days = max(1.0, (end_dt - start_dt).total_seconds() / 86400.0)
        base_daily_kwh = 28.5
        consumption = round(base_daily_kwh * days * rng.uniform(0.9, 1.1), 3)

        if anomaly == "spike":
            consumption = round(consumption * 6.5, 3)
        elif anomaly == "negative":
            consumption = round(-abs(consumption * 0.4), 3)
        elif anomaly in ("outage_4hr", "stale_read"):
            consumption = 0.0

        start_reading = round(rng.uniform(10000.0, 50000.0), 3)
        end_reading = round(start_reading + consumption, 3)
        condition_code = "501000" if anomaly == "clean" else "401000"

        readings.append({
            "sequence": 1,
            "startDateTime": format_iso_dt(start_dt, tz_offset),
            "endDateTime": format_iso_dt(end_dt, tz_offset),
            "mdmStartDateTime": format_mdm_dt(start_dt, tz_offset),
            "mdmEndDateTime": format_mdm_dt(end_dt, tz_offset),
            "startReading": start_reading,
            "endReading": end_reading,
            "quantity": consumption,
            "condition": condition_code,
            "uom": uom,
            "tou": tou
        })
    else:
        # Interval reads
        step = datetime.timedelta(minutes=spi_minutes)
        current = start_dt
        seq = 1
        scale_factor = spi_minutes / 60.0

        # Outage window: 02:00 to 06:00 on first day
        outage_start = start_dt + datetime.timedelta(hours=2)
        outage_end = outage_start + datetime.timedelta(hours=4)

        # Spike window: 14:00 to 15:00 on first day
        spike_start = start_dt + datetime.timedelta(hours=14)
        spike_end = spike_start + datetime.timedelta(hours=1)

        # Negative window: 11:00 to 13:00 on first day
        neg_start = start_dt + datetime.timedelta(hours=11)
        neg_end = neg_start + datetime.timedelta(hours=2)

        # Stale window: 08:00 to 14:00 on first day
        stale_start = start_dt + datetime.timedelta(hours=8)
        stale_end = stale_start + datetime.timedelta(hours=6)
        stale_val = round(1.25 * scale_factor, 4)

        while current < end_dt:
            next_dt = min(current + step, end_dt)
            hour_of_day = current.hour + current.minute / 60.0

            # Diurnal residential/commercial curve (peaks around 18:00, low at 03:00)
            diurnal = 1.2 + 0.8 * math.sin((hour_of_day - 8) * math.pi / 12.0)
            qty = round(max(0.05, diurnal * scale_factor * rng.uniform(0.88, 1.12)), 4)
            condition = "501000"  # Regular / Valid in Oracle MDM
            skip_interval = False

            if anomaly == "outage_4hr":
                if outage_start <= current < outage_end:
                    # Half missing, half zero-filled with power-fail status
                    if current < outage_start + datetime.timedelta(hours=2):
                        skip_interval = True
                    else:
                        qty = 0.0
                        condition = "401000"  # Power Outage / Missing

            elif anomaly == "spike":
                if spike_start <= current < spike_end:
                    qty = round(qty * 8.5, 4)
                    condition = "501000"

            elif anomaly == "negative":
                if neg_start <= current < neg_end:
                    qty = round(-abs(qty * 2.2), 4)
                    condition = "501000"

            elif anomaly == "missing_intervals":
                if rng.random() < 0.15:
                    skip_interval = True

            elif anomaly == "stale_read":
                if stale_start <= current < stale_end:
                    qty = stale_val
                    condition = "501000"

            if not skip_interval:
                readings.append({
                    "sequence": seq,
                    "startDateTime": format_iso_dt(current, tz_offset),
                    "endDateTime": format_iso_dt(next_dt, tz_offset),
                    "mdmStartDateTime": format_mdm_dt(current, tz_offset),
                    "mdmEndDateTime": format_mdm_dt(next_dt, tz_offset),
                    "quantity": qty,
                    "condition": condition,
                    "uom": uom,
                    "tou": tou
                })
                seq += 1

            current = next_dt

    return {
        "imdId": imd_id,
        "businessObject": imd_bo,
        "deviceIdentifier": device_id,
        "measuringComponentId": measuring_component_id,
        "meterType": meter_type.lower(),
        "spiMinutes": spi_minutes if meter_type.lower() == "interval" else None,
        "uom": uom,
        "tou": tou,
        "startDateTime": format_iso_dt(start_dt, tz_offset),
        "endDateTime": format_iso_dt(end_dt, tz_offset),
        "anomalyProfile": anomaly,
        "intervalCount": len(readings),
        "readings": readings
    }


def to_mdm_xml(payload: dict) -> str:
    root = ET.Element("D1-InitialLoadIMD")

    def add_sub(parent, tag, text=None):
        el = ET.SubElement(parent, tag)
        if text is not None and text != "":
            el.text = str(text)
        return el

    add_sub(root, "bo", payload["businessObject"])
    add_sub(root, "externalId", payload["imdId"])
    add_sub(root, "deviceIdentifierNumber", payload["deviceIdentifier"])
    add_sub(root, "measuringComponentId", payload["measuringComponentId"])
    add_sub(root, "imdType", "D1IL" if payload["meterType"] == "interval" else "D1SL")
    add_sub(root, "startDateTime", payload["readings"][0]["mdmStartDateTime"] if payload["readings"] else payload["startDateTime"])
    add_sub(root, "endDateTime", payload["readings"][-1]["mdmEndDateTime"] if payload["readings"] else payload["endDateTime"])

    if payload["meterType"] == "interval" and payload["spiMinutes"]:
        seconds = int(payload["spiMinutes"]) * 60
        hours = seconds // 3600
        mins = (seconds % 3600) // 60
        secs = seconds % 60
        add_sub(root, "secondsPerInterval", f"{hours:02d}:{mins:02d}:{secs:02d}")

    add_sub(root, "uom", payload["uom"])
    if payload["tou"]:
        add_sub(root, "tou", payload["tou"])

    pre_vee = add_sub(root, "preVEE")
    msmts = add_sub(pre_vee, "measurements")

    for r in payload["readings"]:
        m = add_sub(msmts, "measurement")
        add_sub(m, "sequence", r["sequence"])
        add_sub(m, "startDateTime", r["mdmStartDateTime"])
        add_sub(m, "endDateTime", r["mdmEndDateTime"])
        if payload["meterType"] == "scalar":
            add_sub(m, "startMeasurement", r["startReading"])
            add_sub(m, "endMeasurement", r["endReading"])
        add_sub(m, "measurementValue", r["quantity"])
        add_sub(m, "measurementCondition", r["condition"])

    rough_string = ET.tostring(root, encoding="utf-8")
    reparsed = minidom.parseString(rough_string)
    return reparsed.toprettyxml(indent="  ")


def to_mdm_json(payload: dict) -> str:
    return json.dumps(payload, indent=2)
