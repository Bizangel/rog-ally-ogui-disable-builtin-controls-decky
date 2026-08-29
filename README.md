# Ally Controller Disable

A tiny local [Decky Loader](https://deckbrew.xyz/) plugin for the ROG Ally on Bazzite 44.

After Bazzite 44 got rid of Handheld Daemon there is no functionality to disable the Ally's built-in virtual controller.

This plugin restores that functionality in the form of a simple button in the Steam Quick Access Menu. It makes uses of the new InputPlumber backend used by OpenGamepadUI.

How to get controllers back? Simply hold the the armoury crate button and OpenGamepadUI will return and rebind everything for you automatically.

Pressing **Disable virtual controller** runs the equivalent of:

```bash
busctl call org.shadowblip.InputPlumber \
  /org/shadowblip/InputPlumber/CompositeDevice0 \
  org.shadowblip.Input.CompositeDevice \
  SetTargetDevices as 0
```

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

Return to Game Mode, open Decky in the Quick Access Menu (`...`), and select **Ally Controller Disable**.
