import type { LucideIcon } from "lucide-react";
import { FastForward, Keyboard, Mic, Music, Rewind, Shuffle, Speaker } from "lucide-react";
import type { VariantType } from "@/lib/types";

interface IconProps {
  as: LucideIcon;
  fill?: boolean;
  spin?: boolean;
  className?: string;
}

/** Icoană Lucide, cu conturul de 1,75 din design system. */
export function Icon({ as: Glyph, fill, spin, className = "" }: IconProps) {
  return <Glyph aria-hidden="true" className={`mv-i${fill ? " mv-i--fill" : ""}${spin ? " mv-spin" : ""} ${className}`} />;
}

export const VARIANT_ICON: Record<VariantType, LucideIcon> = {
  original: Music,
  sped_up: FastForward,
  slowed_reverb: Rewind,
  bass_boost: Speaker,
  acapella: Mic,
  karaoke: Keyboard,
  mashup: Shuffle,
};

