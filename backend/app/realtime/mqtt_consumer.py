import json
import random
import time
from typing import Any

import paho.mqtt.client as mqtt


def connect_client(host: str, port: int, on_payload: Any) -> mqtt.Client:
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, protocol=mqtt.MQTTv5)
    client.will_set("mcl/v1/status/consumer", payload="OFFLINE", qos=1, retain=False)

    def on_connect(client: mqtt.Client, userdata: Any, flags: Any, reason_code: Any, properties: Any = None) -> None:
        client.subscribe("mcl/v1/in/+/+/+/telemetry", qos=0)
        client.subscribe("mcl/v1/in/+/+/+/status", qos=1)
        client.subscribe("mcl/v1/in/+/+/+/heartbeat", qos=1)
        client.subscribe("mcl/v1/out/+/events", qos=1)
        client.subscribe("mcl/v1/out/+/coordination", qos=1)

    def on_message(client: mqtt.Client, userdata: Any, msg: mqtt.MQTTMessage) -> None:
        try:
            payload = json.loads(msg.payload.decode("utf-8"))
            on_payload(msg.topic, payload)
        except (ValueError, UnicodeDecodeError) as exc:
            # A malformed source message is isolated; its callback/task cannot stop other sources.
            on_payload(msg.topic, {"_quarantine_reason": "decode_error", "_detail": str(exc)})

    client.on_connect = on_connect
    client.on_message = on_message
    for delay in [1, 2, 4, 8]:
        try:
            client.connect(host, port, keepalive=10)
            return client
        except OSError:
            time.sleep(delay + random.random())
    raise RuntimeError("mqtt connection failed")
