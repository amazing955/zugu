import { Text, View } from "react-native";
import { colors, radii, typography } from "../../theme/tokens";

type StatusTone = "blue" | "green" | "orange" | "red" | "neutral";

const toneColors: Record<StatusTone, { bg: string; text: string; dot: string }> = {
  blue: { bg: colors.lightBlue, text: colors.blue, dot: colors.blue },
  green: { bg: colors.greenLight, text: colors.green, dot: colors.green },
  orange: { bg: "#FFF4E2", text: "#A96A00", dot: colors.orange },
  red: { bg: "#FDEDEE", text: colors.red, dot: colors.red },
  neutral: { bg: "#F2F5F9", text: colors.muted, dot: colors.muted },
};

export function StatusBadge({
  label,
  tone = "neutral",
}: {
  label: string;
  tone?: StatusTone;
}) {
  const palette = toneColors[tone];
  return (
    <View
      className="flex-row items-center gap-1.5 self-start px-2.5 py-1.5"
      style={{ backgroundColor: palette.bg, borderRadius: radii.pill }}
    >
      <View style={{ width: 6, height: 6, borderRadius: radii.pill, backgroundColor: palette.dot }} />
      <Text style={{ color: palette.text, fontFamily: typography.family.bold, fontSize: 11 }}>
        {label}
      </Text>
    </View>
  );
}
