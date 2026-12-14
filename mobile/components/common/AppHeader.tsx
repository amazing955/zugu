import { Pressable, Text, View } from "react-native";
import type { ReactNode } from "react";
import { AppIcon } from "./Icon";
import { colors, spacing, typography } from "../../theme/tokens";

export function AppHeader({
  title,
  onBack,
  right,
}: {
  title: string;
  onBack?: () => void;
  right?: ReactNode;
}) {
  return (
    <View className="flex-row items-center justify-between" style={{ minHeight: 60 }}>
      <View style={{ width: 42 }}>
        {onBack ? (
          <Pressable
            accessibilityRole="button"
            accessibilityLabel="Go back"
            onPress={onBack}
            style={({ pressed }) => ({
              width: 40,
              height: 40,
              alignItems: "center",
              justifyContent: "center",
              borderRadius: 14,
              backgroundColor: colors.white,
              borderWidth: 1,
              borderColor: colors.border,
              opacity: pressed ? 0.7 : 1,
            })}
          >
            <AppIcon name="back" color={colors.text} />
          </Pressable>
        ) : null}
      </View>
      <Text
        numberOfLines={1}
        style={{
          flex: 1,
          textAlign: "center",
          color: colors.ink,
          fontFamily: typography.family.extraBold,
          fontSize: 16,
          paddingHorizontal: spacing.sm,
        }}
      >
        {title}
      </Text>
      <View style={{ width: 42, alignItems: "flex-end", justifyContent: "center" }}>{right}</View>
    </View>
  );
}
