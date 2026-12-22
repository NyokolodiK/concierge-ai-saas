export type WidgetTheme = "light" | "dark";

export interface QuoteCardData {
  quote_id: string;
  room_id: string;
  room_name: string;
  check_in: string;
  check_out: string;
  guests: number;
  nights: number;
  subtotal_zar_cents: number;
  deposit_zar_cents: number;
  deposit_percentage: number;
  perks?: string[];
  image_url?: string;
  payment_url?: string;
}

export interface HandoffData {
  manager_name: string;
  whatsapp_number?: string | null;
  reason: string;
  urgency: "low" | "medium" | "high";
}

export interface ChatMessage {
  id: string;
  role: "guest" | "assistant";
  content: string;
  timestamp: string;
  quotes?: QuoteCardData[];
  handoff?: HandoffData | null;
  guardrail_triggered?: string | null;
}

export interface WidgetConfig {
  propertyId: string;
  lodgeName: string;
  whatsappNumber: string;
  apiUrl: string;
  theme: WidgetTheme;
}
