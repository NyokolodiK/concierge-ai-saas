import { isOpen, tooltipDismissed } from "../state";

interface LauncherProps {
  lodgeName: string;
}

export function Launcher({ lodgeName }: LauncherProps) {
  return (
    <div class="wc-launcher-wrap">
      {!tooltipDismissed.value && (
        <div class="wc-tooltip" role="status">
          <span>Checking dates? Get an instant ZAR quote.</span>
          <button
            type="button"
            class="wc-tooltip-close"
            aria-label="Dismiss tip"
            onClick={() => {
              tooltipDismissed.value = true;
            }}
          >
            ×
          </button>
        </div>
      )}
      <button
        type="button"
        class="wc-launcher-btn"
        aria-label={`Chat with ${lodgeName}`}
        onClick={() => {
          isOpen.value = true;
        }}
      >
        <span class="wc-online-dot" aria-hidden="true" />
        <span>Chat with {lodgeName}</span>
      </button>
    </div>
  );
}
