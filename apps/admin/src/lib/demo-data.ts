export interface BookingRecord {
  ref: string;
  guestName: string;
  roomName: string;
  channel: "WhatsApp" | "Web Widget";
  checkIn: string;
  nights: number;
  totalZar: number;
  depositZar: number;
  payfastRef: string | null;
  status: "Confirmed" | "Pending Deposit" | "Checked In";
}

export interface ConversationMessage {
  id: string;
  role: "guest" | "assistant" | "staff";
  content: string;
  timestamp: string;
  toolPills?: string[];
}

export interface InboxConversation {
  id: string;
  guestName: string;
  channel: "WhatsApp" | "Web Widget";
  language: string;
  status: "needs_human" | "ai_active" | "human_takeover";
  lastActivity: string;
  preview: string;
  handoffReason: string | null;
  quoteSummary: {
    roomName: string;
    dates: string;
    totalZar: number;
    depositZar: number;
    payfastRef: string | null;
  } | null;
  internalNotes: string;
  messages: ConversationMessage[];
}

export interface RoomInventoryItem {
  code: string;
  name: string;
  maxGuests: number;
  totalUnits: number;
  weekdayZar: number;
  weekendZar: number;
  availability7d: number[];
}

export const REVENUE_TREND_30D = [
  { label: "W1", whatsapp: 42000, widget: 28000 },
  { label: "W2", whatsapp: 48500, widget: 31000 },
  { label: "W3", whatsapp: 56000, widget: 35400 },
  { label: "W4", whatsapp: 64100, widget: 39600 },
];

export const RECENT_BOOKINGS: BookingRecord[] = [
  {
    ref: "#BS-9041",
    guestName: "Lukas Weber",
    roomName: "Luxury Bushveld Chalet",
    channel: "WhatsApp",
    checkIn: "2026-07-10",
    nights: 3,
    totalZar: 16000,
    depositZar: 8000,
    payfastRef: "PF-1094821",
    status: "Confirmed",
  },
  {
    ref: "#BS-9042",
    guestName: "Sarah van Wyk",
    roomName: "Two-Bedroom Safari Villa",
    channel: "Web Widget",
    checkIn: "2026-07-17",
    nights: 2,
    totalZar: 19600,
    depositZar: 9800,
    payfastRef: "PF-1094855",
    status: "Confirmed",
  },
  {
    ref: "#BS-9043",
    guestName: "Claire Dubois",
    roomName: "Tented River Suite",
    channel: "WhatsApp",
    checkIn: "2026-07-24",
    nights: 2,
    totalZar: 7800,
    depositZar: 3900,
    payfastRef: null,
    status: "Pending Deposit",
  },
  {
    ref: "#BS-9044",
    guestName: "Sipho Dlamini",
    roomName: "Luxury Bushveld Chalet",
    channel: "Web Widget",
    checkIn: "2026-07-28",
    nights: 2,
    totalZar: 9600,
    depositZar: 4800,
    payfastRef: "PF-1094902",
    status: "Confirmed",
  },
];

export const INITIAL_CONVERSATIONS: InboxConversation[] = [
  {
    id: "conv-1",
    guestName: "Lukas Weber",
    channel: "WhatsApp",
    language: "German (DE)",
    status: "needs_human",
    lastActivity: "2m ago",
    preview: "Können wir einen privaten Transfer ab Hoedspruit (HDS) buchen?",
    handoffReason: "Guest requested custom dietary + late-gate arrival after 18:00.",
    quoteSummary: {
      roomName: "Luxury Bushveld Chalet",
      dates: "10–13 Jul 2026 (3 nights)",
      totalZar: 16000,
      depositZar: 8000,
      payfastRef: "PF-1094821",
    },
    internalNotes: "VIP returning guest. Confirm HDS transfer driver & gluten-free boma menu.",
    messages: [
      {
        id: "m1",
        role: "guest",
        content: "Hallo! Haben Sie vom 10. bis 13. Juli ein Chalet für 2 Personen frei?",
        timestamp: "17:42",
      },
      {
        id: "m2",
        role: "assistant",
        content:
          "Guten Tag Lukas! Unser Luxury Bushveld Chalet ist verfügbar: R16,000 gesamt (50% Anzahlung R8,000 via PayFast). Solar-Backup & 2 Pirschfahrten täglich inklusive.",
        timestamp: "17:42",
        toolPills: ["Tool: check_availability", "Tool: calculate_quote"],
      },
      {
        id: "m3",
        role: "guest",
        content:
          "Super, Anzahlung ist erledigt. Unser Flug landet erst um 18:15 in HDS — können wir einen privaten Transfer buchen?",
        timestamp: "17:45",
      },
      {
        id: "m4",
        role: "assistant",
        content:
          "Ich verbinde Sie direkt mit Thandiwe Nkosi an der Rezeption für die späte Gate-Einfahrt nach 18:00.",
        timestamp: "17:45",
        toolPills: ["Tool: escalate_to_human(high)"],
      },
    ],
  },
  {
    id: "conv-2",
    guestName: "Sarah van Wyk",
    channel: "Web Widget",
    language: "English (EN)",
    status: "ai_active",
    lastActivity: "14m ago",
    preview: "PayFast 50% deposit completed for Two-Bedroom Safari Villa.",
    handoffReason: null,
    quoteSummary: {
      roomName: "Two-Bedroom Safari Villa",
      dates: "17–19 Jul 2026 (2 nights)",
      totalZar: 19600,
      depositZar: 9800,
      payfastRef: "PF-1094855",
    },
    internalNotes: "Family of 4; requested child-friendly game drive vehicle.",
    messages: [
      {
        id: "m5",
        role: "guest",
        content: "Do you have solar power during load-shedding and Starlink Wi-Fi?",
        timestamp: "17:20",
      },
      {
        id: "m6",
        role: "assistant",
        content:
          "Yes! Bushveld Sanctuary Lodge runs 100% on commercial solar + lithium battery backup with 150+ Mbps Starlink Wi-Fi across all villas.",
        timestamp: "17:20",
        toolPills: ["Tool: search_property_knowledge"],
      },
    ],
  },
  {
    id: "conv-3",
    guestName: "Claire Dubois",
    channel: "WhatsApp",
    language: "French (FR)",
    status: "needs_human",
    lastActivity: "31m ago",
    preview: "Pouvons-nous payer le solde par virement EFT?",
    handoffReason: "Guest asked about EFT bank transfer alternative to PayFast.",
    quoteSummary: {
      roomName: "Tented River Suite",
      dates: "24–26 Jul 2026 (2 nights)",
      totalZar: 7800,
      depositZar: 3900,
      payfastRef: null,
    },
    internalNotes: "Send FNB ZAR bank details if guest prefers EFT.",
    messages: [
      {
        id: "m7",
        role: "guest",
        content: "Bonjour, pouvons-nous payer l'acompte de 50% par virement bancaire?",
        timestamp: "17:04",
      },
    ],
  },
];

export const ROOM_INVENTORY: RoomInventoryItem[] = [
  {
    code: "LUX-CHALET",
    name: "Luxury Bushveld Chalet",
    maxGuests: 2,
    totalUnits: 4,
    weekdayZar: 4800,
    weekendZar: 5600,
    availability7d: [3, 2, 1, 2, 4, 4, 3],
  },
  {
    code: "FAM-VILLA",
    name: "Two-Bedroom Safari Villa",
    maxGuests: 4,
    totalUnits: 2,
    weekdayZar: 8500,
    weekendZar: 9800,
    availability7d: [2, 2, 0, 0, 1, 2, 2],
  },
  {
    code: "TENT-SUITE",
    name: "Tented River Suite",
    maxGuests: 2,
    totalUnits: 3,
    weekdayZar: 3900,
    weekendZar: 4500,
    availability7d: [3, 3, 2, 1, 2, 3, 3],
  },
];
