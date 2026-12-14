"""Check the production clock's UTC dates and its async timeout."""

import asyncio
from datetime import UTC

import pytest

from deploydesk_gateway.clock import Clock


def test_clock_uses_utc_and_cancels_waiting_work():
    """Use the real clock for UTC month names and cancel a wait when its deadline is already due."""

    async def run():
        clock = Clock()
        assert clock.now().tzinfo is UTC
        with pytest.raises(TimeoutError):
            async with clock.timeout(0):
                await asyncio.Event().wait()

    asyncio.run(run())
