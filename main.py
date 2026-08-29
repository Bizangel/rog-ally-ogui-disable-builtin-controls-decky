import asyncio


class Plugin:
    async def disable_controller(self) -> dict[str, str]:
        process = await asyncio.create_subprocess_exec(
            "/usr/bin/busctl",
            "call",
            "org.shadowblip.InputPlumber",
            "/org/shadowblip/InputPlumber/CompositeDevice0",
            "org.shadowblip.Input.CompositeDevice",
            "SetTargetDevices",
            "as",
            "0",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        _, stderr = await process.communicate()

        if process.returncode != 0:
            raise RuntimeError(stderr.decode().strip() or "busctl failed")

        return {"message": "Ally virtual controller disabled."}
