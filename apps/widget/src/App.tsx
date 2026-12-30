import { useEffect } from "preact/hooks";
import { isOpen, loadWidgetHistory } from "./state";
import { WIDGET_STYLES } from "./styles";
import type { WidgetConfig } from "./types";
import { ChatPanel } from "./components/ChatPanel";
import { Launcher } from "./components/Launcher";

interface AppProps {
  config: WidgetConfig;
}

export function App({ config }: AppProps) {
  useEffect(() => {
    void loadWidgetHistory(config);
  }, [config.propertyId, config.apiUrl]);

  return (
    <>
      <style>{WIDGET_STYLES}</style>
      <div class="wc-root">
        {isOpen.value ? (
          <ChatPanel config={config} />
        ) : (
          <Launcher lodgeName={config.lodgeName} />
        )}
      </div>
    </>
  );
}
