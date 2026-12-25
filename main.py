import asyncio
import subprocess
import threading
from pathlib import Path


USB_DEVICES = Path("/sys/bus/usb/devices")
XPAD_DRIVER = Path("/sys/bus/usb/drivers/xpad")
STATE_FILE = Path("/run/ally-controller-disable/interface")
BOARD_FILE = Path("/sys/class/dmi/id/board_name")
INPUTPLUMBER_SERVICE = "inputplumber.service"

# ROG Ally (base model, RC71L) built-in controller.
BOARD_NAME = "RC71L"
USB_VENDOR_ID = "045e"
USB_PRODUCT_ID = "028e"
USB_INTERFACE_NUMBER = "00"

# Serialize reads and toggles in this plugin process, including if a caller is cancelled.
_LOCK = threading.Lock()


class Plugin:
    async def get_controller_state(self) -> dict[str, object]:
        return await asyncio.to_thread(_run_locked, _get_controller_state)

    async def toggle_controller(self) -> dict[str, object]:
        return await asyncio.to_thread(_run_locked, _toggle_controller)


def _run_locked(operation):
    with _LOCK:
        return operation()


def _read(path: Path) -> str:
    try:
        return path.read_text().strip().lower()
    except OSError:
        return ""


def _check_supported_board() -> None:
    board = _read(BOARD_FILE).upper()
    if board != BOARD_NAME:
        raise RuntimeError(
            f"This plugin currently supports only the base ROG Ally (RC71L); found {board or 'unknown'}."
        )


def _is_builtin_candidate(interface: Path) -> bool:
    # USB interface names look like "1-2:1.0". Its USB device is "1-2".
    device_name = interface.name.split(":", 1)[0]
    device = USB_DEVICES / device_name

    return (
        _read(device / "idVendor") == USB_VENDOR_ID
        and _read(device / "idProduct") == USB_PRODUCT_ID
        and _read(interface / "bInterfaceNumber") == USB_INTERFACE_NUMBER
    )


def _find_unique_controller() -> Path:
    matches = [
        interface
        for interface in USB_DEVICES.glob("*:*")
        if _is_builtin_candidate(interface)
    ]

    if len(matches) != 1:
        found = ", ".join(interface.name for interface in matches) or "none"
        raise RuntimeError(
            "Could not safely identify exactly one built-in controller "
            f"(matching interfaces: {found}). Disconnect any wired Xbox 360 "
            "controller and try again."
        )

    return matches[0]


def _get_controller_interface() -> Path:
    # Keep the exact interface selected when disabling, so restore targets the
    # same device even though it is no longer listed under the xpad driver.
    if STATE_FILE.exists():
        name = STATE_FILE.read_text().strip()
        if not name or Path(name).name != name:
            raise RuntimeError("Invalid saved controller interface state.")

        interface = USB_DEVICES / name
        if not _is_builtin_candidate(interface):
            raise RuntimeError(
                f"Saved interface {name} is missing or no longer matches the RC71L controller."
            )
        return interface

    return _find_unique_controller()


def _driver_name(interface: Path) -> str | None:
    try:
        return (interface / "driver").resolve(strict=True).name
    except OSError:
        return None


def _systemctl(*args: str) -> None:
    result = subprocess.run(
        ["/usr/bin/systemctl", *args, INPUTPLUMBER_SERVICE],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip()
        raise RuntimeError(detail or f"systemctl {' '.join(args)} failed")


def _write_sysfs(control: Path, interface_name: str) -> None:
    # Writing the interface name to xpad's sysfs control attaches/detaches it.
    control.write_text(interface_name + "\n")


def _disable_controller(interface: Path) -> dict[str, object]:
    if _driver_name(interface) != "xpad":
        raise RuntimeError(
            f"{interface.name} is not currently bound to xpad; refusing to unbind it."
        )

    # Record recovery information before changing the service or driver.
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    try:
        STATE_FILE.write_text(interface.name + "\n")
    except OSError:
        STATE_FILE.unlink(missing_ok=True)
        raise

    try:
        # The runtime mask prevents InputPlumber from recreating its virtual
        # gamepad during this boot and is automatically cleared on reboot.
        _systemctl("mask", "--runtime", "--now")
        _write_sysfs(XPAD_DRIVER / "unbind", interface.name)

        if _driver_name(interface) == "xpad":
            raise RuntimeError(f"xpad did not release {interface.name}.")
    except Exception as error:
        try:
            _enable_controller(interface)
        except Exception as recovery_error:
            raise RuntimeError(
                f"Disabling failed: {error}. Automatic recovery also failed: "
                f"{recovery_error}. Try enabling again or reboot."
            ) from error
        raise RuntimeError(f"Disabling failed: {error}. Controller restored.") from error

    return {
        "enabled": False,
        "message": "Built-in controller disabled. Reboot to restore it if needed.",
    }


def _enable_controller(interface: Path) -> dict[str, object]:
    driver = _driver_name(interface)
    if driver is None:
        _write_sysfs(XPAD_DRIVER / "bind", interface.name)
    elif driver != "xpad":
        raise RuntimeError(
            f"{interface.name} is bound to {driver}, not xpad; refusing to change it."
        )

    _systemctl("unmask", "--runtime")
    _systemctl("start")
    STATE_FILE.unlink(missing_ok=True)

    return {"enabled": True, "message": "Built-in controller re-enabled."}


def _get_controller_state() -> dict[str, object]:
    _check_supported_board()
    interface = _get_controller_interface()
    driver = _driver_name(interface)

    if driver not in (None, "xpad"):
        raise RuntimeError(f"Controller interface is unexpectedly bound to {driver}.")

    # A saved interface means restoration is still needed, even if the driver
    # was already rebound before a later unmask/start operation failed.
    if STATE_FILE.exists():
        return {"enabled": False}
    if driver != "xpad":
        raise RuntimeError(
            "Controller is unbound but has no plugin recovery state. Reboot to restore it."
        )
    return {"enabled": True}


def _toggle_controller() -> dict[str, object]:
    _check_supported_board()
    interface = _get_controller_interface()

    if STATE_FILE.exists():
        return _enable_controller(interface)
    return _disable_controller(interface)
