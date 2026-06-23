"""Unit-Tests für rollout_runner Hilfsfunktionen (kein Ansible/SSH nötig)."""

import asyncio

import rollout_runner


def test_approve_no_event_returns_false():
    """approve() ohne wartenden Rollout gibt False zurück."""
    assert rollout_runner.approve(999999) is False


def test_approve_sets_event():
    import asyncio

    async def _run():
        ev = asyncio.Event()
        rollout_runner._approval_events[42] = ev
        result = rollout_runner.approve(42)
        assert result is True
        assert ev.is_set()
        rollout_runner._approval_events.pop(42, None)

    asyncio.get_event_loop().run_until_complete(_run())


def test_approve_cleans_up_after_set():
    import asyncio

    async def _run():
        ev = asyncio.Event()
        rollout_runner._approval_events[43] = ev
        rollout_runner.approve(43)
        # Event bleibt im Dict bis runner es entfernt
        assert 43 in rollout_runner._approval_events
        rollout_runner._approval_events.pop(43, None)

    asyncio.get_event_loop().run_until_complete(_run())


def test_broadcast_is_callable():
    """_broadcast() muss als Coroutine aufrufbar sein."""
    coro = rollout_runner._broadcast(1, "running", 0, "test")
    assert asyncio.iscoroutine(coro)
    # Coroutine ohne laufende Event-Loop schließen
    coro.close()
