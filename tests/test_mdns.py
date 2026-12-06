from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

from adapters.mdns import MdnsAdvertiser, _is_usable_lan_ipv4, get_lan_ipv4_addresses


def test_is_usable_lan_ipv4_filters_loopback_and_link_local():
    assert _is_usable_lan_ipv4("192.168.1.42") is True
    assert _is_usable_lan_ipv4("10.0.0.5") is True
    assert _is_usable_lan_ipv4("127.0.0.1") is False
    assert _is_usable_lan_ipv4("169.254.10.2") is False
    assert _is_usable_lan_ipv4("0.0.0.0") is False


def test_get_lan_ipv4_addresses_returns_non_empty_list():
    ips = get_lan_ipv4_addresses()
    assert isinstance(ips, list)
    assert len(ips) >= 1
    assert "192.168.56.1" not in ips


def test_mdns_advertiser_registers_and_unregisters_service():
    async def _run():
        mock_aiozc = MagicMock()
        mock_aiozc.async_register_service = AsyncMock()
        mock_aiozc.async_unregister_service = AsyncMock()
        mock_aiozc.async_close = AsyncMock()

        with (
            patch("adapters.mdns.get_lan_ipv4_addresses", return_value=["192.168.1.42"]),
            patch("zeroconf.asyncio.AsyncZeroconf", return_value=mock_aiozc),
        ):
            advertiser = MdnsAdvertiser("_transitmind._tcp.local.", "TransitMind API", 8000)
            started = await advertiser.start()
            assert started is True
            assert advertiser.advertised_ips == ["192.168.1.42"]
            mock_aiozc.async_register_service.assert_awaited_once()

            info = mock_aiozc.async_register_service.call_args.args[0]
            assert info.type == "_transitmind._tcp.local."
            assert info.name == "TransitMind API._transitmind._tcp.local."
            assert info.port == 8000

            await advertiser.stop()
            mock_aiozc.async_unregister_service.assert_awaited_once_with(info)
            mock_aiozc.async_close.assert_awaited_once()

    asyncio.run(_run())
