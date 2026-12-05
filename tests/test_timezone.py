"""Timezone: an empty MB#573 reply must not wipe a known timezone, and the
heartbeat asks again (RemoteID 0x0000 over TLS) while it is still blank."""
import asyncio, sys, types, importlib.util
root = sys.argv[1]
sys.modules["aiohttp"] = types.ModuleType("aiohttp")
pkg = types.ModuleType("lithe_audio"); pkg.__path__ = [root]; sys.modules["lithe_audio"] = pkg
for name in ("const", "lithe_client"):
    spec = importlib.util.spec_from_file_location(f"lithe_audio.{name}", f"{root}/{name}.py")
    mod = importlib.util.module_from_spec(spec); sys.modules[f"lithe_audio.{name}"] = mod; spec.loader.exec_module(mod)
lc = sys.modules["lithe_audio.lithe_client"]

c = lc.LitheClient("127.0.0.1", port=7777, use_tls=True)
notes = []
c.register_callback(lambda: notes.append(c.state.timezone))
c._handle_push(573, "Europe/London\x00".rstrip("\x00"))
assert c.state.timezone == "Europe/London" and notes == ["Europe/London"]
c._handle_push(573, "")
assert c.state.timezone == "Europe/London" and len(notes) == 1, notes
print("1 empty reply keeps timezone OK")

sent = []
async def fake_send(cmd_type, mbid, payload, remote_id=0xAAAA):
    sent.append((mbid, remote_id))
c._send = fake_send
c.state.timezone = ""
c.state.connected = True
class W:
    def is_closing(self): return False
c._writer = W()
async def run():
    orig_sleep = asyncio.sleep
    calls = {"n": 0}
    async def fast_sleep(t):
        calls["n"] += 1
        if t == 30.0 and calls["n"] > 1:
            c.state.connected = False
        await orig_sleep(0)
    lc.asyncio.sleep = fast_sleep
    try:
        await c._heartbeat_loop()
    finally:
        lc.asyncio.sleep = orig_sleep
asyncio.run(run())
assert (573, 0x0000) in sent and (573, 0xAAAA) not in sent, sent
print("2 heartbeat retries timezone with RemoteID 0x0000 OK")

sent.clear(); c.state.timezone = "Europe/London"; c.state.connected = True
asyncio.run(run())
assert all(m != 573 for m, _ in sent), sent
print("3 heartbeat stops asking once known OK")
print("ALL TIMEZONE TESTS PASS")
