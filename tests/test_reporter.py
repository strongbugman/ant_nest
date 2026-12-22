import asyncio

import pytest

from ant_nest.reporter import Reporter


@pytest.mark.asyncio
async def test_ant_report(caplog):
    caplog.set_level("INFO")
    item = {}
    reporter = Reporter(slot=0.1)
    # request report
    reporter.report(item)
    assert reporter._records["dict"].count == 1
    assert reporter._records["dict"].last_count == 0
    # dropped item
    reporter.report(item, dropped=True)
    assert reporter._records["dict"].dropped_count == 1
    assert reporter._records["dict"].dropped_last_count == 0
    reporter.report(item)
    # waiting log twice, nothing new in the second slot
    await asyncio.sleep(0.25)
    reporter.close()
    assert "Get 2 dict in total with 2/0.1 rate" in caplog.messages
    assert "Get 2 dict in total with 0/0.1 rate" in caplog.messages
    assert "Drop 1 dict in total with 1/0.1 rate" in caplog.messages
    assert "Drop 1 dict in total with 0/0.1 rate" in caplog.messages
