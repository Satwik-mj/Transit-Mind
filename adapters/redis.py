from typing import Any

class RedisAdapter:
    def __init__(self, url: str):
        self.url = url
        self._client = None

    def connect(self):
        try:
            import redis
            self._client = redis.Redis.from_url(self.url, decode_responses=True)
            self._client.ping()
            return True
        except Exception:
            self._client = None
            return False

    def set_json(self, key: str, value: Any, ttl: int = 300) -> None:
        if self._client:
            import json
            self._client.setex(key, ttl, json.dumps(value))

    def get_json(self, key: str):
        if not self._client:
            return None
        import json
        raw = self._client.get(key)
        return json.loads(raw) if raw else None
