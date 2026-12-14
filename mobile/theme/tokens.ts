export const colors = {
  blue: "#087A43",
  darkBlue: "#075B35",
  lightBlue: "#E8F4ED",
  text: "#17243B",
  background: "#F6F8F7",
  muted: "#89919D",
  border: "#E8ECE9",
  green: "#078447",
  greenLight: "#E8F4ED",
  orange: "#E99A24",
  red: "#DC4C50",
  white: "#FFFFFF",
  ink: "#101D35",
  surface: "#FFFFFF",
  soft: "#F8FAFD",
  navy: "#10213D",
} as const;

export const spacing = {
  xs: 4,
  sm: 8,
  md: 12,
  lg: 16,
  xl: 20,
  xxl: 24,
  xxxl: 32,
} as const;

export const radii = {
  sm: 10,
  md: 16,
  lg: 22,
  xl: 28,
  pill: 999,
} as const;

export const typography = {
  family: {
    regular: "Manrope_400Regular",
    medium: "Manrope_500Medium",
    semiBold: "Manrope_600SemiBold",
    bold: "Manrope_700Bold",
    extraBold: "Manrope_800ExtraBold",
  },
  size: {
    caption: 12,
    body: 14,
    subtitle: 16,
    title: 22,
    display: 30,
  },
} as const;

export const shadows = {
  card: {
    shadowColor: "#0A6338",
    shadowOffset: { width: 0, height: 5 },
    shadowOpacity: 0.055,
    shadowRadius: 16,
    elevation: 2,
  },
  button: {
    shadowColor: "#078447",
    shadowOffset: { width: 0, height: 5 },
    shadowOpacity: 0.18,
    shadowRadius: 12,
    elevation: 3,
  },
} as const;

export const buttonSizes = {
  height: 54,
  compactHeight: 46,
} as const;

export const inputStyles = {
  height: 56,
  borderWidth: 1,
  borderRadius: radii.md,
  paddingHorizontal: spacing.lg,
} as const;
