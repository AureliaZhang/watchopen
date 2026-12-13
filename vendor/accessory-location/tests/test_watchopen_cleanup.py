from argparse import Namespace

import pytest

from accessory_location import cli


async def test_every_resource_is_closed_when_link_cleanup_raises(monkeypatch):
    closed = []

    class Phone:
        async def start_lockdown_service(self, name):
            return object()

        async def close(self):
            closed.append("phone")

    class Link:
        def __init__(self, *args):
            pass

        async def handshake(self):
            raise RuntimeError("synthetic handshake failure")

        async def close(self):
            closed.append("link")
            raise RuntimeError("synthetic cleanup failure")

    class Auth:
        def __init__(self, *args):
            pass

        async def close(self):
            closed.append("auth")

    async def connect(**kwargs):
        return Phone()

    monkeypatch.setattr(cli, "create_using_usbmux", connect)
    monkeypatch.setattr(cli, "Link", Link)
    monkeypatch.setattr(cli, "AuthenticationProvider", Auth)
    with pytest.raises(RuntimeError, match="synthetic cleanup failure"):
        await cli.run(Namespace(transport="usb", auth_helper="synthetic"))
    assert sorted(closed) == ["auth", "link", "phone"]
