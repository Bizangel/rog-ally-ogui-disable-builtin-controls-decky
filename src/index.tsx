import { callable, definePlugin, toaster } from "@decky/api";
import { ButtonItem, PanelSection, PanelSectionRow, staticClasses } from "@decky/ui";

const disableController = callable<[], { message: string }>("disable_controller");

function Content() {
  const onClick = async () => {
    try {
      const { message } = await disableController();
      toaster.toast({ title: "Ally Controller", body: message });
    } catch (error) {
      toaster.toast({
        title: "Ally Controller",
        body: `Could not disable the controller: ${String(error)}`,
      });
    }
  };

  return (
    <PanelSection title="Ally Controller">
      <PanelSectionRow>
        <ButtonItem layout="below" onClick={onClick}>
          Disable virtual controller
        </ButtonItem>
      </PanelSectionRow>
    </PanelSection>
  );
}

export default definePlugin(() => ({
  name: "Ally Controller Disable",
  titleView: <div className={staticClasses.Title}>Ally Controller</div>,
  content: <Content />,
  icon: <div>🎮</div>,
}));
