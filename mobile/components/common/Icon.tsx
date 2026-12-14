import type { ReactNode } from "react";
import Svg, { Circle, Path, Rect } from "react-native-svg";

type IconName = "home" | "rides" | "profile" | "bell" | "back" | "pin" | "shield" | "bike" | "clock";

const paths: Record<IconName, (color: string) => ReactNode> = {
  home: (color) => (
    <>
      <Path d="m3 11 9-8 9 8M5 10v10h14V10M9 20v-6h6v6" stroke={color} />
    </>
  ),
  rides: (color) => (
    <>
      <Rect x="5" y="3" width="14" height="18" rx="3" stroke={color} />
      <Path d="M8 8h8M8 12h8M8 16h5" stroke={color} />
    </>
  ),
  profile: (color) => (
    <>
      <Circle cx="12" cy="8" r="4" stroke={color} />
      <Path d="M4 21c.8-5 4-7 8-7s7.2 2 8 7" stroke={color} />
    </>
  ),
  bell: (color) => (
    <>
      <Path d="M18 9a6 6 0 0 0-12 0c0 7-3 7-3 8h18c0-1-3-1-3-8ZM10 21h4" stroke={color} />
    </>
  ),
  back: (color) => <Path d="m15 18-6-6 6-6" stroke={color} />,
  pin: (color) => (
    <>
      <Path d="M20 10c0 5-8 11-8 11S4 15 4 10a8 8 0 1 1 16 0Z" stroke={color} />
      <Circle cx="12" cy="10" r="2.5" stroke={color} />
    </>
  ),
  shield: (color) => (
    <>
      <Path d="M12 3 5 6v5c0 5 3 8 7 10 4-2 7-5 7-10V6Z" stroke={color} />
      <Path d="m9 12 2 2 4-5" stroke={color} />
    </>
  ),
  bike: (color) => (
    <>
      <Circle cx="6" cy="17" r="3" stroke={color} />
      <Circle cx="18" cy="17" r="3" stroke={color} />
      <Path d="m6 17 4-8h4l4 8M9 17h6l-3-5H8M15 6h3" stroke={color} />
    </>
  ),
  clock: (color) => (
    <>
      <Circle cx="12" cy="12" r="9" stroke={color} />
      <Path d="M12 7v5l4 2" stroke={color} />
    </>
  ),
};

export function AppIcon({
  name,
  size = 22,
  color = "#172B4D",
}: {
  name: IconName;
  size?: number;
  color?: string;
}) {
  return (
    <Svg width={size} height={size} viewBox="0 0 24 24" fill="none" strokeWidth={1.8}>
      {paths[name](color)}
    </Svg>
  );
}
