from __future__ import annotations

import logging
import socket
from typing import Any

logger = logging.getLogger(__name__)


_VIRTUAL_ADAPTER_KEYWORDS = (
    "virtualbox",
    "host-only",
    "vmware",
    "vethernet",
    "hyper-v",
    "docker",
    "wsl",
    "loopback",
    "npcap",
    "hamachi",
    "zerotier",
    "tailscale",
)


def _is_usable_lan_ipv4(ip: str) -> bool:
    if not ip or ip.startswith("127.") or ip.startswith("169.254.") or ip == "0.0.0.0":
        return False
    return True


def _is_virtual_adapter(name: str | None) -> bool:
    lowered = (name or "").lower()
    return any(keyword in lowered for keyword in _VIRTUAL_ADAPTER_KEYWORDS)


def get_lan_ipv4_addresses() -> list[str]:
    """Return the primary outbound LAN IPv4 address (or non-virtual adapter IPs)."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.connect(("8.8.8.8", 80))
            primary = probe.getsockname()[0]
            if _is_usable_lan_ipv4(primary):
                return [primary]
    except OSError:
        pass

    ordered: list[str] = []
    try:
        import ifaddr

        for adapter in ifaddr.get_adapters():
            if _is_virtual_adapter(getattr(adapter, "nice_name", None)) or _is_virtual_adapter(
                getattr(adapter, "name", None)
            ):
                continue
            for ip_info in adapter.ips:
                ip = ip_info.ip
                if isinstance(ip, str) and _is_usable_lan_ipv4(ip) and ip not in ordered:
                    ordered.append(ip)
    except Exception:
        pass

    if not ordered:
        try:
            hostname_ip = socket.gethostbyname(socket.gethostname())
            if _is_usable_lan_ipv4(hostname_ip):
                ordered.append(hostname_ip)
        except OSError:
            pass

    return ordered or ["127.0.0.1"]


class MdnsAdvertiser:
    """Publishes the TransitMind HTTP API over mDNS/DNS-SD for same-LAN discovery."""

    def __init__(
        self,
        service_type: str,
        service_name: str,
        port: int,
        properties: dict[str, Any] | None = None,
    ) -> None:
        self.service_type = service_type if service_type.endswith(".") else f"{service_type}."
        self.service_name = service_name
        self.port = port
        self.properties = dict(properties or {})
        self._aiozc = None
        self._info = None
        self.advertised_ips: list[str] = []

    async def start(self) -> bool:
        if self._aiozc is not None:
            return True
        try:
            from zeroconf import ServiceInfo
            from zeroconf.asyncio import AsyncZeroconf

            ips = get_lan_ipv4_addresses()
            self.advertised_ips = ips
            raw_host = socket.gethostname().split(".")[0] or "transitmind"
            safe_host = "".join(ch if ch.isalnum() or ch == "-" else "-" for ch in raw_host).strip("-") or "transitmind"
            instance_name = f"{self.service_name}.{self.service_type}"
            props = {
                "path": "/v1",
                "ip": ips[0],
                **{k: str(v) for k, v in self.properties.items()},
            }
            self._info = ServiceInfo(
                type_=self.service_type,
                name=instance_name,
                addresses=[socket.inet_aton(ip) for ip in ips],
                port=self.port,
                properties=props,
                server=f"{safe_host}.local.",
            )
            self._aiozc = AsyncZeroconf()
            await self._aiozc.async_register_service(self._info)
            logger.info(
                "mDNS advertising %s on %s:%s",
                instance_name,
                ", ".join(ips),
                self.port,
            )
            return True
        except Exception as exc:
            logger.warning("mDNS advertisement disabled or failed: %s", exc)
            await self.stop()
            return False

    async def stop(self) -> None:
        aiozc = self._aiozc
        info = self._info
        self._aiozc = None
        self._info = None
        if aiozc is None:
            return
        try:
            if info is not None:
                await aiozc.async_unregister_service(info)
        except Exception as exc:
            logger.debug("mDNS unregister failed: %s", exc)
        try:
            await aiozc.async_close()
        except Exception as exc:
            logger.debug("mDNS close failed: %s", exc)
