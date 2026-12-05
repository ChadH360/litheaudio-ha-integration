"""EQ/DSP settings on the V3 go through the MB#111 tunnel, not MB#112."""
import asyncio, sys, types, importlib.util
root = sys.argv[1]
sys.modules["aiohttp"] = types.ModuleType("aiohttp")
pkg = types.ModuleType("lithe_audio"); pkg.__path__ = [root]; sys.modules["lithe_audio"] = pkg
for name in ("const", "lithe_client"):
    spec = importlib.util.spec_from_file_location(f"lithe_audio.{name}", f"{root}/{name}.py")
    mod = importlib.util.module_from_spec(spec); sys.modules[f"lithe_audio.{name}"] = mod; spec.loader.exec_module(mod)
lc = sys.modules["lithe_audio.lithe_client"]; const = sys.modules["lithe_audio.const"]

async def main():
    got = []
    async def handler(r, w):
        data = await r.read(64); got.append(data)
        # MCU echoes the new treble value as a state record
        w.write(bytes([0x00, 0x04, 0x00, 0x09, 0x01, 0xF1])); await w.drain()
        await asyncio.sleep(0.2); w.close()
    server = await asyncio.start_server(handler, "127.0.0.1", 0)
    lc.DSP_TUNNEL_PORT = server.sockets[0].getsockname()[1]
    c = lc.LitheClient("127.0.0.1", port=7777, use_tls=True)
    c.product = const.PRODUCT_V3
    luci = []
    async def fake_write(pkt): luci.append(pkt)
    c._write_packet = fake_write
    await c.async_dsp_command(const.DSP_EQ_BANDS, -1, const.DSP_TREBLE_FIELD)
    assert got == [bytes([0x00, 0x04, (0x09 + 0x02 + 0xF1) & 0xFF, 0x09, 0x02, 0xF1])], got
    assert luci == [], "must not also send MB#112"
    print("1 treble -1 sent through tunnel:", got[0].hex(" "))
    print("  state after echo: treble =", c.state.dsp_treble)

    # Tunnel unavailable -> falls back to MB#112 on the LUCI socket
    server.close(); await server.wait_closed()
    class W:
        def is_closing(self): return False
    c._writer = W()
    async def fake_send(*a, **k): pass
    c._send = fake_send
    await c.async_dsp_command(const.DSP_LOUDNESS, 1)
    assert len(luci) == 1 and luci[0][2] == 0x02, luci
    print("2 fallback to MB#112 when tunnel is down OK")
asyncio.run(main())
print("ALL DSP TUNNEL TESTS PASS")
