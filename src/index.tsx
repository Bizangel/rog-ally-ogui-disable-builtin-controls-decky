import { useEffect, useState } from "react";
import { callable, definePlugin, toaster } from "@decky/api";
import { ButtonItem, PanelSection, PanelSectionRow, staticClasses } from "@decky/ui";

type ControllerState = { enabled: boolean; message?: string };

const getControllerState = callable<[], ControllerState>("get_controller_state");
const toggleController = callable<[], ControllerState>("toggle_controller");

function Content() {
  const [enabled, setEnabled] = useState<boolean | null>(null);
  const [busy, setBusy] = useState(false);

  const refreshState = async () => {
    try {
      const state = await getControllerState();
      setEnabled(state.enabled);
    } catch (error) {
      toaster.toast({
        title: "Ally Controller",
        body: `Could not read controller state: ${String(error)}`,
      });
    }
  };

  useEffect(() => {
    void refreshState();
  }, []);

  const onClick = async () => {
    setBusy(true);
    try {
      const state = await toggleController();
      setEnabled(state.enabled);
      toaster.toast({ title: "Ally Controller", body: state.message ?? "Controller state changed." });
    } catch (error) {
      toaster.toast({
        title: "Ally Controller",
        body: `Could not toggle the controller: ${String(error)}`,
      });
      await refreshState();
    } finally {
      setBusy(false);
    }
  };

  const label = enabled === false ? "Enable built-in controller" : "Disable built-in controller";

  return (
    <PanelSection title="Ally Controller">
      <PanelSectionRow>
        <ButtonItem
          layout="below"
          disabled={busy || enabled === null}
          onClick={onClick}
        >
          {enabled === null ? "Checking controller…" : label}
        </ButtonItem>
      </PanelSectionRow>
    </PanelSection>
  );
}

export default definePlugin(() => ({
  name: "Ally Controller Toggle",
  titleView: <div className={staticClasses.Title}>Ally Controller</div>,
  content: <Content />,
  icon: <div>🎮</div>,
}));
