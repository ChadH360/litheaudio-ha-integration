import asyncio, sys, types, importlib.util, time, os
root, outdir = sys.argv[1], sys.argv[2]
ha = types.ModuleType("homeassistant"); core = types.ModuleType("homeassistant.core")
core.HomeAssistant = object; sys.modules["homeassistant"] = ha; sys.modules["homeassistant.core"] = core
spec = importlib.util.spec_from_file_location("freeze_recorder", f"{root}/freeze_recorder.py")
fr = importlib.util.module_from_spec(spec); spec.loader.exec_module(fr)

class Hass:
    def __init__(self, loop):
        self.loop = loop; self.data = {}
        self.config = types.SimpleNamespace(path=lambda n: os.path.join(outdir, n))
    async def async_add_executor_job(self, fn, *a):
        return await self.loop.run_in_executor(None, fn, *a)

def runaway_lithe_like_loop():
    junk = []
    t = time.monotonic()
    while time.monotonic() - t < 13:      # never yields to the event loop
        junk.append(b"x" * 1000)

async def main():
    hass = Hass(asyncio.get_running_loop())
    await fr.async_start(hass)
    await asyncio.sleep(3)                  # healthy: nothing should be dumped
    path = os.path.join(outdir, fr.FILENAME)
    healthy = open(path).read()
    assert "Thread" not in healthy, "dumped while healthy"
    runaway_lithe_like_loop()               # freeze the loop for 13 s
    await asyncio.sleep(0.5)
    await fr.async_stop(hass)
    text = open(path).read()
    assert "runaway_lithe_like_loop" in text, text[-2000:]
    print(text[text.index("Thread"):][:600])
    print("FREEZE RECORDER TEST PASS")
asyncio.run(main())
