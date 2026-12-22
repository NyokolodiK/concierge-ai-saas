import { render } from "preact";
import { App } from "./App";
import type { WidgetConfig, WidgetTheme } from "./types";

const OBSERVED_ATTRIBUTES = [
  "property-id",
  "lodge-name",
  "whatsapp-number",
  "api-url",
  "theme",
] as const;

export class HotelConciergeWidgetElement extends HTMLElement {
  private mountPoint: HTMLDivElement | null = null;

  static get observedAttributes(): readonly string[] {
    return OBSERVED_ATTRIBUTES;
  }

  connectedCallback(): void {
    if (!this.shadowRoot) {
      const shadow = this.attachShadow({ mode: "open" });
      this.mountPoint = document.createElement("div");
      shadow.appendChild(this.mountPoint);
    }
    this.renderWidget();
  }

  attributeChangedCallback(): void {
    this.renderWidget();
  }

  disconnectedCallback(): void {
    if (this.mountPoint) {
      render(null, this.mountPoint);
    }
  }

  private getConfig(): WidgetConfig {
    const rawTheme = this.getAttribute("theme");
    const theme: WidgetTheme = rawTheme === "dark" ? "dark" : "light";
    return {
      propertyId:
        this.getAttribute("property-id") || "11111111-1111-1111-1111-111111111111",
      lodgeName: this.getAttribute("lodge-name") || "Bushveld Sanctuary Lodge",
      whatsappNumber: this.getAttribute("whatsapp-number") || "+27825550142",
      apiUrl: this.getAttribute("api-url") || "http://localhost:8000",
      theme,
    };
  }

  private renderWidget(): void {
    if (!this.mountPoint) return;
    render(<App config={this.getConfig()} />, this.mountPoint);
  }
}

if (typeof window !== "undefined" && !customElements.get("hotel-concierge-widget")) {
  customElements.define("hotel-concierge-widget", HotelConciergeWidgetElement);
}
