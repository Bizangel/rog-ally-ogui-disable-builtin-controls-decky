import asyncio
import importlib.util
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch


spec = importlib.util.spec_from_file_location(
    "ally_controller_plugin", Path(__file__).resolve().parents[1] / "main.py"
)
plugin = importlib.util.module_from_spec(spec)
spec.loader.exec_module(plugin)


class ControllerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.usb = root / "usb"
        self.usb.mkdir()
        self.xpad = root / "xpad"
        self.xpad.mkdir()
        self.board = root / "board"
        self.board.write_text("RC71L\n")
        self.state = root / "run" / "interface"
        self.interface = self.add_device("1-2")
        (self.interface / "driver").symlink_to(self.xpad)
        self.calls = []
        self.failures = set()

        patches = patch.multiple(
            plugin,
            USB_DEVICES=self.usb,
            XPAD_DRIVER=self.xpad,
            BOARD_FILE=self.board,
            STATE_FILE=self.state,
            _systemctl=self.systemctl,
            _write_sysfs=self.write_sysfs,
        )
        patches.start()
        self.addCleanup(patches.stop)

    def add_device(self, name):
        device = self.usb / name
        device.mkdir()
        (device / "idVendor").write_text("045e\n")
        (device / "idProduct").write_text("028e\n")
        interface = self.usb / f"{name}:1.0"
        interface.mkdir()
        (interface / "bInterfaceNumber").write_text("00\n")
        return interface

    def systemctl(self, *args):
        self.calls.append(args)
        if args[0] in self.failures:
            raise RuntimeError(f"simulated {args[0]} failure")

    def write_sysfs(self, control, name):
        self.assertEqual(name, self.interface.name)
        if control.name in self.failures:
            raise RuntimeError(f"simulated {control.name} failure")
        driver = self.interface / "driver"
        if control.name == "unbind":
            driver.unlink()
        elif control.name == "bind":
            driver.symlink_to(self.xpad)
        else:
            self.fail(f"Unexpected sysfs control: {control}")

    def test_disable_and_enable(self):
        self.assertEqual(plugin._get_controller_state(), {"enabled": True})
        self.assertFalse(plugin._toggle_controller()["enabled"])
        self.assertEqual(self.state.read_text().strip(), self.interface.name)
        self.assertEqual(plugin._get_controller_state(), {"enabled": False})
        self.assertTrue(plugin._toggle_controller()["enabled"])
        self.assertFalse(self.state.exists())
        self.assertEqual(plugin._get_controller_state(), {"enabled": True})
        self.assertEqual(self.calls, [
            ("mask", "--runtime", "--now"),
            ("unmask", "--runtime"),
            ("start",),
        ])

    def test_unsupported_board_is_rejected(self):
        self.board.write_text("RC72LA\n")
        with self.assertRaisesRegex(RuntimeError, "supports only"):
            plugin._toggle_controller()
        self.assertEqual(self.calls, [])
        self.assertFalse(self.state.exists())

    def test_matching_external_controller_is_rejected(self):
        self.add_device("5-1")
        with self.assertRaisesRegex(RuntimeError, "exactly one"):
            plugin._toggle_controller()
        self.assertEqual(self.calls, [])
        self.assertFalse(self.state.exists())

    def test_disable_failure_attempts_recovery(self):
        self.failures.add("unbind")
        with self.assertRaisesRegex(RuntimeError, "Controller restored"):
            plugin._toggle_controller()
        self.assertFalse(self.state.exists())
        self.assertEqual(plugin._get_controller_state(), {"enabled": True})
        self.assertEqual(self.calls[-2:], [("unmask", "--runtime"), ("start",)])

    def test_failed_mask_also_attempts_recovery(self):
        self.failures.add("mask")
        with self.assertRaisesRegex(RuntimeError, "Controller restored"):
            plugin._toggle_controller()
        self.assertEqual(self.calls, [
            ("mask", "--runtime", "--now"),
            ("unmask", "--runtime"),
            ("start",),
        ])
        self.assertFalse(self.state.exists())

    def test_unbind_error_after_detach_rebinds_during_recovery(self):
        write_sysfs = self.write_sysfs

        def fail_after_unbind(control, name):
            write_sysfs(control, name)
            if control.name == "unbind":
                raise RuntimeError("simulated error after detach")

        with patch.object(plugin, "_write_sysfs", fail_after_unbind):
            with self.assertRaisesRegex(RuntimeError, "Controller restored"):
                plugin._toggle_controller()
        self.assertEqual(plugin._driver_name(self.interface), "xpad")
        self.assertFalse(self.state.exists())

    def test_failed_recovery_can_be_retried(self):
        self.failures.update({"unbind", "start"})
        with self.assertRaisesRegex(RuntimeError, "Automatic recovery also failed"):
            plugin._toggle_controller()
        self.assertTrue(self.state.exists())
        self.assertEqual(plugin._get_controller_state(), {"enabled": False})
        self.failures.clear()
        self.assertTrue(plugin._toggle_controller()["enabled"])
        self.assertFalse(self.state.exists())

    def test_start_failure_after_bind_can_be_retried(self):
        plugin._toggle_controller()
        self.failures.add("start")
        with self.assertRaisesRegex(RuntimeError, "simulated start failure"):
            plugin._toggle_controller()
        self.assertEqual(plugin._driver_name(self.interface), "xpad")
        self.assertTrue(self.state.exists())
        self.assertEqual(plugin._get_controller_state(), {"enabled": False})
        self.failures.clear()
        self.assertTrue(plugin._toggle_controller()["enabled"])
        self.assertFalse(self.state.exists())

    def test_unmask_failure_after_bind_can_be_retried(self):
        plugin._toggle_controller()
        self.failures.add("unmask")
        with self.assertRaisesRegex(RuntimeError, "simulated unmask failure"):
            plugin._toggle_controller()
        self.assertEqual(plugin._driver_name(self.interface), "xpad")
        self.assertEqual(plugin._get_controller_state(), {"enabled": False})
        self.failures.clear()
        self.assertTrue(plugin._toggle_controller()["enabled"])
        self.assertFalse(self.state.exists())

    def test_bind_failure_can_be_retried(self):
        plugin._toggle_controller()
        self.failures.add("bind")
        with self.assertRaisesRegex(RuntimeError, "simulated bind failure"):
            plugin._toggle_controller()
        self.assertEqual(plugin._get_controller_state(), {"enabled": False})
        self.failures.clear()
        self.assertTrue(plugin._toggle_controller()["enabled"])

    def test_unbound_without_plugin_state_is_not_assumed_owned(self):
        (self.interface / "driver").unlink()
        with self.assertRaisesRegex(RuntimeError, "no plugin recovery state"):
            plugin._get_controller_state()
        with self.assertRaisesRegex(RuntimeError, "not currently bound"):
            plugin._toggle_controller()
        self.assertEqual(self.calls, [])


class LockTests(unittest.IsolatedAsyncioTestCase):
    async def test_cancelled_call_keeps_lock_until_thread_finishes(self):
        entered = threading.Event()
        release = threading.Event()
        second_entered = threading.Event()

        def first():
            entered.set()
            if not release.wait(2):
                raise TimeoutError("First operation was not released")

        def second():
            second_entered.set()

        with patch.object(plugin, "_get_controller_state", first), \
             patch.object(plugin, "_toggle_controller", second):
            instance = plugin.Plugin()
            first_task = asyncio.create_task(instance.get_controller_state())
            try:
                self.assertTrue(await asyncio.to_thread(entered.wait, 1))
                first_task.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await first_task
                second_task = asyncio.create_task(instance.toggle_controller())
                self.assertFalse(await asyncio.to_thread(second_entered.wait, 0.1))
                release.set()
                await asyncio.wait_for(second_task, 2)
                self.assertTrue(second_entered.is_set())
            finally:
                release.set()


if __name__ == "__main__":
    unittest.main()
