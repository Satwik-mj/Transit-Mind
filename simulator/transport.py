from __future__ import annotations
import asyncio, hashlib, hmac, json, time
from abc import ABC, abstractmethod
import httpx

class Transport(ABC):
    @abstractmethod
    async def send(self, path: str, payload: dict) -> bool: ...

class HttpTransport(Transport):
    def __init__(self, server: str, api_key: str = "", retries: int = 3, timeout: float = 5.0):
        self.server = server.rstrip("/")
        self.api_key = api_key
        self.retries = retries
        self.timeout = timeout
        self.client = httpx.AsyncClient(timeout=timeout)

    def sign(self, payload: dict) -> str:
        raw = json.dumps({k: v for k, v in payload.items() if k != "signature"}, sort_keys=True, default=str).encode()
        return hmac.new(self.api_key.encode(), raw, hashlib.sha256).hexdigest() if self.api_key else "DEV"

    async def send(self, path: str, payload: dict) -> bool:
        payload = dict(payload)
        payload["signature"] = self.sign(payload)
        for attempt in range(self.retries + 1):
            try:
                response = await self.client.post(self.server + path, json=payload, headers={"X-API-Key": self.api_key} if self.api_key else {})
                if 200 <= response.status_code < 300:
                    return True
                if response.status_code in {400, 401, 409, 422}:
                    print(f"rejected {response.status_code}: {response.text[:300]}")
                    return False
            except httpx.HTTPError as exc:
                if attempt == self.retries:
                    print(f"transport failed: {exc}")
                    return False
            await asyncio.sleep(0.25 * (2 ** attempt))
        return False

    async def close(self):
        await self.client.aclose()

class MqttTransport(Transport):
    def __init__(self, broker: str, topic_prefix: str = "transitmind"):
        self.broker = broker
        self.topic_prefix = topic_prefix
        try:
            import paho.mqtt.client as mqtt
        except ImportError as exc:
            raise RuntimeError("MQTT transport requires paho-mqtt") from exc
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        self.client.connect(broker)
        self.client.loop_start()

    async def send(self, path: str, payload: dict) -> bool:
        topic = self.topic_prefix + path.replace("/", ".")
        info = self.client.publish(topic, json.dumps(payload), qos=1)
        return info.rc == 0

    async def close(self):
        self.client.loop_stop()
        self.client.disconnect()
