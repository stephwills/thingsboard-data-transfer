"""This script enables a user to transfer telemetry data from a source device to a target device."""

import os
import csv
import requests
from datetime import datetime, timezone


# Change these settings to match your use case
TB_URL = "https://riverflow.io"
TB_USERNAME = "stephanie.wills13@imperial.ac.uk"
TB_PASSWORD = os.getenv("TB_PASSWORD")
SOURCE_DEVICE_ID = "" # Copy device ID from the device details page
DESTINATION_DEVICE_ID = ""

# To save downloaded data from the source device (not needed for the transfer)
DOWNLOAD_FILE = "downloaded_data.csv"

# Optional start and end times (leave as default if you want to transfer all data)
START_TIME = int(datetime(2020, 1, 1, tzinfo=timezone.utc).timestamp() * 1000)
END_TIME = int(datetime.now(timezone.utc).timestamp() * 1000)

# Batch size for uploading data in chunks
BATCH_SIZE = 100
# Limit on number of values to download (if there is more data, it won't all be transferred!)
DATA_LIMIT = 100000

# Map of the key name in the source device (key) to the key name in the target device (value)
# Leave blank to transfer all keys as-is
KEY_MAP = {
    # "h": "h",
    # "t": "t",
}


def login():
    """Log into Thingsboard and return an authentication token."""
    response = requests.post(
        f"{TB_URL}/api/auth/login",
        json={
            "username": TB_USERNAME,
            "password": TB_PASSWORD,
        },
        timeout=30,
    )
    response.raise_for_status()
    return response.json()["token"]


def download_data(headers):
    """Download telemetry data from the source device using the keys specified in the KEY_MAP."""
    url = (
        f"{TB_URL}/api/plugins/telemetry/"
        f"DEVICE/{SOURCE_DEVICE_ID}/values/timeseries"
    )

    params = {
        "keys": ",".join(KEY_MAP.keys()),
        "startTs": START_TIME,
        "endTs": END_TIME,
        "limit": DATA_LIMIT,
        "agg": "NONE",
        "orderBy": "ASC"
    }

    response = requests.get(
        url,
        headers=headers,
        params=params,
        timeout=60,
    )
    response.raise_for_status()

    return response.json()


def get_all_keys(headers):
    """Return every telemetry key on the source device."""
    response = requests.get(
        f"{TB_URL}/api/plugins/telemetry/DEVICE/{SOURCE_DEVICE_ID}/keys/timeseries",
        headers=headers,
        timeout=30,
    )
    response.raise_for_status()
    return response.json()


def save_to_csv(data):
    """Save the prepared data to a CSV file."""
    fieldnames = ["TIMESTAMP"] + list(KEY_MAP.values())

    with open(DOWNLOAD_FILE, "w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()

        for row in data:
            csv_row = {
                "TIMESTAMP": datetime.fromtimestamp(
                    row["ts"] / 1000,
                    tz=timezone.utc
                ).strftime("%Y-%m-%d %H:%M:%S")
            }

            csv_row.update(row["values"])
            writer.writerow(csv_row)

    print("Saved downloaded data to:", DOWNLOAD_FILE)


def prepare_data(downloaded_data):
    """Prepare the downloaded telemetry data for uploading by combining keys into timestamped rows."""
    # Combine the separate telemetry keys into timestamped rows
    timestamps = {}

    for key in KEY_MAP:
        for point in downloaded_data.get(key, []):
            ts = point["ts"]

            if ts not in timestamps:
                timestamps[ts] = {}

            try:
                value = float(point["value"])
            except (TypeError, ValueError):
                value = point["value"]

            timestamps[ts][KEY_MAP[key]] = value

    # Convert to the format required by the upload API
    data = []

    for ts, values in sorted(timestamps.items()):
        data.append({
            "ts": ts,
            "values": values
        })

    return data


def upload_data(data, headers):
    url = (
        f"{TB_URL}/api/plugins/telemetry/"
        f"DEVICE/{DESTINATION_DEVICE_ID}/timeseries/ANY"
    )

    for i in range(0, len(data), BATCH_SIZE):
        batch = data[i:i + BATCH_SIZE]

        response = requests.post(
            url,
            headers=headers,
            json=batch,
            timeout=60,
        )
        response.raise_for_status()

        print(
            f"Uploaded batch {i // BATCH_SIZE + 1}: "
            f"{len(batch)} records"
        )

    print("Total records uploaded:", len(data))


def check_for_overlapping_ts(data, headers):
    """This function will check if the target device has any data within the time range of the downloaded data."""
    timestamps_by_key = {} # {key: [list of timestamps], ...}

    for row in data:
        for key in row["values"]:
            timestamps_by_key.setdefault(key, []).append(row["ts"])

    url = (
        f"{TB_URL}/api/plugins/telemetry/"
        f"DEVICE/{DESTINATION_DEVICE_ID}/values/timeseries"
    )

    for key, timestamps in timestamps_by_key.items():
        # See if the target device has data for that key between the max and min timestamps
        response = requests.get(
            url,
            headers=headers,
            params={
                "keys": key,
                "startTs": min(timestamps) - 1,
                "endTs": max(timestamps) + 1,
                "limit": 1,
                "agg": "NONE",
                "orderBy": "ASC",
            },
            timeout=60,
        )
        response.raise_for_status()

        if response.json().get(key):
            raise RuntimeError(
                f"Upload stopped: destination key {key!r} has overlapping data."
            )


if __name__ == "__main__":
    token = login()
    print("Logged in")

    headers = {
        "X-Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }

    # Get all device keys if KEY_MAP is empty
    if not KEY_MAP:
        keys = get_all_keys(headers)
        KEY_MAP.update({key: key for key in keys})
        print(f"Using keys from device: {list(keys)}")

    print("Downloading source device data")
    downloaded_data = download_data(headers)
    data = prepare_data(downloaded_data)
    print("Number of timestamped records:", len(data))

    save_to_csv(data)
    print("Data saved to CSV: ", DOWNLOAD_FILE)

    check_for_overlapping_ts(data, headers)
    print("No overlapping timestamps found")

    upload_data(data, headers)
    print("Data uploaded to destination device")
