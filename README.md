# Ally Built-in Controller Toggle

A small [Decky Loader](https://deckbrew.xyz/) plugin for the **base/original ASUS ROG Ally (RC71L)** running Bazzite. It adds a toggle button to the Steam Quick Access Menu to disable or re-enable the built-in controller.

> **Supported device:** ROG Ally RC71L only. This is not intended for the ROG Ally X or other handhelds.

## How it works

When disabling the built-in controller, the plugin:

1. Temporarily masks and stops the `inputplumber` service for the current boot. This prevents InputPlumber from retaining or recreating its virtual gamepad.
2. Unbinds the RC71L's built-in `xpad` USB interface (`045e:028e`) so Steam cannot read the physical controller directly.

When re-enabled, it binds that interface again, removes the runtime mask, and starts InputPlumber.

The plugin identifies the controller using the RC71L board name, USB vendor/product IDs, and interface number. It fails closed if it cannot identify exactly one matching interface. A wired Xbox 360 controller can use the same USB IDs; disconnect one before toggling if the plugin reports an ambiguous match.

InputPlumber is stopped while the built-in controller is disabled, so other features that depend on it may also be unavailable during that time.

## Recovery

The disable is runtime-only. If re-enabling fails, try the **Enable built-in controller** button again. If the toggle is unavailable or something goes wrong, **reboot the Ally**. The kernel will bind the controller again, the runtime systemd mask will be cleared, and the `/run` state used by the plugin will be removed.

The plugin does not track InputPlumber's previous state: enabling always removes its runtime mask and starts it. It does not run `systemctl disable`. If you previously disabled or persistently masked InputPlumber using another method, restore its boot configuration separately.

## Build

Install Node.js and npm, then run:

```bash
npm install
npm run build
```

The ready-to-install plugin is created at:

```text
out/AllyControllerDisable/
```

## Install

Decky Loader must already be installed. In Desktop Mode, copy the generated plugin folder into Decky's plugins directory and restart Decky:

```bash
mkdir -p "$HOME/homebrew/plugins"
cp -r out/AllyControllerDisable "$HOME/homebrew/plugins/"
sudo systemctl restart plugin_loader.service
```

Return to Game Mode, open Decky in the Quick Access Menu (`...`), and use the **Ally Controller Toggle** button.
