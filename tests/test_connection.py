import asyncio, sys, types, importlib.util, time
root = sys.argv[1]
# Load the client module as part of a fake package (no Home Assistant needed)
sys.modules["aiohttp"] = types.ModuleType("aiohttp")  # stub: not used by the connection code
pkg = types.ModuleType("lithe_audio"); pkg.__path__ = [root]; sys.modules["lithe_audio"] = pkg
for name in ("const", "lithe_client"):
    spec = importlib.util.spec_from_file_location(f"lithe_audio.{name}", f"{root}/{name}.py")
    mod = importlib.util.module_from_spec(spec); sys.modules[f"lithe_audio.{name}"] = mod; spec.loader.exec_module(mod)
lc = sys.modules["lithe_audio.lithe_client"]

async def main():
    # A fake speaker that accepts the connection then never sends anything
    async def handler(r, w):
        await asyncio.sleep(3600)
    server = await asyncio.start_server(handler, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]

    c = lc.LitheClient("127.0.0.1", port=port, use_tls=False)
    notified = []
    c.register_callback(lambda: notified.append(c.state.connected))

    # --- 1. reconnect tears down the previous connection's tasks
    async def fake_tasks():
        c._reader, c._writer = await asyncio.open_connection("127.0.0.1", port)
        c.state.connected = True
        c._read_task = asyncio.create_task(c._read_loop())
        c._heartbeat_task = asyncio.create_task(c._heartbeat_loop())
        c._spawn(asyncio.sleep(3600))
    await fake_tasks()
    old = (c._read_task, c._heartbeat_task, list(c._background_tasks), c._writer)
    c._buf = b"stale"
    c._teardown_connection(); await asyncio.sleep(0.05)
    assert old[0].cancelled() and old[1].cancelled() and all(t.cancelled() for t in old[2]), "tasks not cancelled"
    assert old[3].transport.is_closing() and c._writer is None and c._buf == b"" and not c.state.connected
    print("1 teardown OK")

    # --- 2. silent speaker: read loop gives up and reports the loss
    await fake_tasks()
    lc_timeout = 0.3
    orig_wait_for = asyncio.wait_for
    async def fast_wait_for(aw, timeout):  # shrink the 90 s idle timeout for the test
        return await orig_wait_for(aw, min(timeout, lc_timeout))
    lc.asyncio.wait_for = fast_wait_for
    notified.clear()
    t0 = time.monotonic()
    await orig_wait_for(c._read_task, 2)
    assert not c.state.connected and notified == [False] and c._writer is None, (notified,)
    assert c._heartbeat_task.cancelled() or c._heartbeat_task.done()
    print(f"2 idle timeout OK ({time.monotonic()-t0:.2f}s)")
    lc.asyncio.wait_for = orig_wait_for

    # --- 3. write that never drains: times out, marks lost, raises, never blocks others forever
    await fake_tasks()
    class StuckWriter:
        def __init__(s, real): s.real = real; s.transport = real.transport
        def is_closing(s): return s.real.is_closing()
        def write(s, d): pass
        async def drain(s): await asyncio.sleep(3600)
    c._writer = StuckWriter(c._writer)
    lc.asyncio.wait_for = fast_wait_for
    try:
        await c._write_packet(b"x")
        raise SystemExit("expected ConnectionError")
    except ConnectionError:
        pass
    lc.asyncio.wait_for = orig_wait_for
    assert not c.state.connected and c._writer is None
    # the lock must be free again
    assert not c._send_lock.locked()
    await c._send(0x01, 90, "")   # no writer: returns immediately, no hang
    print("3 write timeout OK")

    # --- 4. many connect/drop cycles leave no tasks behind
    def client_tasks():  # ignore the fake speaker's own per-connection handlers
        return [t for t in asyncio.all_tasks() if t.get_coro().__qualname__.split(".")[-1] != "handler"]
    before = len(client_tasks())
    for _ in range(50):
        await fake_tasks(); c._teardown_connection()
    await asyncio.sleep(0.1)
    after = len(client_tasks())
    assert after <= before + 1, (before, after)
    print(f"4 50 cycles OK (tasks before={before} after={after})")

    # --- 5. TLS context is built once
    calls = []
    orig = lc.LitheClient._build_tls_context
    lc.LitheClient._build_tls_context = staticmethod(lambda a, b: calls.append(1) or orig(None, None))
    t = lc.LitheClient("127.0.0.1", port=1, use_tls=True)  # nothing listens on port 1
    for _ in range(3):
        try: await t.async_connect()
        except Exception: pass
    assert len(calls) == 1, calls
    print("5 TLS context cached OK")
    server.close()

asyncio.run(main())
print("ALL CONNECTION TESTS PASS")
