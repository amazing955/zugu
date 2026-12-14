import { Pressable, Text, View } from "react-native";
import type { MobileUserRole } from "../../types/auth";
import { colors, radii, spacing, typography } from "../../theme/tokens";

export function RoleToggle({
  role,
  onChange,
}: {
  role: MobileUserRole;
  onChange: (role: MobileUserRole) => void;
}) {
  return (
    <View style={{ gap: spacing.sm }} accessibilityRole="radiogroup">
      {(["PASSENGER", "RIDER"] as const).map((option) => {
        const selected = role === option;
        const title = option === "PASSENGER" ? "Passenger" : "Rider";
        const description = option === "PASSENGER"
          ? "Book rides and travel around your city."
          : "Receive trip requests and earn as a rider.";
        return (
          <Pressable
            key={option}
            accessibilityRole="radio"
            accessibilityState={{ checked: selected }}
            onPress={() => onChange(option)}
            style={{
              minHeight: 68,
              flexDirection: "row",
              alignItems: "center",
              gap: spacing.md,
              paddingHorizontal: spacing.md,
              paddingVertical: spacing.sm,
              borderRadius: radii.md,
              borderWidth: selected ? 2 : 1,
              borderColor: selected ? colors.green : "#DCE5E0",
              backgroundColor: selected ? "#F0F8F2" : colors.white,
            }}
          >
            <View style={{
              width: 22,
              height: 22,
              borderRadius: 11,
              borderWidth: 2,
              borderColor: selected ? colors.green : "#AAB7AF",
              alignItems: "center",
              justifyContent: "center",
              backgroundColor: colors.white,
            }}>
              {selected ? <View style={{ width: 10, height: 10, borderRadius: 5, backgroundColor: colors.green }} /> : null}
            </View>
            <View style={{ flex: 1, gap: 3 }}>
              <Text style={{ color: colors.ink, fontFamily: typography.family.extraBold, fontSize: 13 }}>{title}</Text>
              <Text style={{ color: colors.muted, fontFamily: typography.family.medium, fontSize: 10 }}>{description}</Text>
            </View>
            <Text style={{ color: selected ? colors.green : colors.muted, fontFamily: typography.family.bold, fontSize: 10 }}>
              {selected ? "SELECTED" : "CHOOSE"}
            </Text>
          </Pressable>
        );
      })}
    </View>
  );
}
