// Pirate ship example · THE CAST: data only (styles and resting faces). The shape of the character is the kit's; here goes YOUR theme.
// Rule (references/character_sheet.md): 2-4 big saturated shapes per character, readable by the hat or the hair and one or two garments; at most ONE mark on the face.
// Invented designs: no names, logos or symbols from any existing series.
import type { Style3 } from "../../kit/character/build";
import type { Face } from "../../kit/character/skeleton";

const SKIN = "#FFF3E3", SHIRT = "#F8EEDF";   // skin warmed by the afternoon light (the site light tints the whole character)
const BASE = { stripeA: "#E54826", stripeB: "#F9F0E7", bandana: "#E13525", dots: "#FBEDE6", skin: SKIN, skinShade: [0.82, 0.78, 0.94] as [number, number, number] };
const RED = "#E3352B", BLUE = "#2F62C9", NAVY = "#27409A", GOLD = "#F2B92E";

export interface CastMember { id: string; style: Style3; face: Face }

/** the CAPTAIN: navy coat open over a light shirt, gold buttons, red sash, tricorn with a gold trim and a big mustache */
export const CAPTAIN: CastMember = {
  id: "captain",
  style: {
    ...BASE, width: 1.14,
    clothes: [{ t: "plain", color: NAVY }, { t: "open", s0: 0.46, s1: 1.28, a0: 0.1, a1: 0.3, inner: SHIRT }, { t: "buttons", ang: 0.5, s0: 0.62, s1: 0.94, n: 3, r: 0.04, color: GOLD },
      { t: "buttons", ang: -0.5, s0: 0.62, s1: 0.94, n: 3, r: 0.04, color: GOLD }, { t: "band", s0: 0.28, s1: 0.46, color: RED }],
    hat: { t: "tricorn", color: "#22306B", trim: GOLD },
    hair: { color: "#3B2A26", theta: 0.75 },   // from the front it stays inside the tricorn; from behind it covers the head down to the nape
    mark: { t: "mustache" },
  },
  face: { eyes: "moon", lid: 0.42, mouth: "teeth", mouthTilt: -0.12, mouthScale: 1.05, brows: { ang: -0.14, height: 0 }, eyesY: 0.035 },
};

/** the DECKHAND: the kit's standard striped shirt in blue, a yellow polka-dot bandana, round eyes and a smile */
export const DECKHAND: CastMember = {
  id: "deckhand",
  style: { ...BASE, stripeA: BLUE, stripeB: "#F7F0E8", bandana: "#F5B72A", dots: "#FFF6E2" },
  face: { eyes: "O", mouth: "smile", eyesY: 0.02 },
};

/** the deckhand's face when he hears the order: a wide grin with raised brows */
export const DECKHAND_GRIN: Face = { eyes: "arc", mouth: "laugh", mouthOpen: 0.8, brows: { ang: 0.16, height: 0.05 }, eyesY: 0.02 };
