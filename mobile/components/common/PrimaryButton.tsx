import { ActivityIndicator, Pressable, Text } from "react-native";
import type { ReactNode } from "react";
import { buttonSizes, colors, radii, shadows, typography } from "../../theme/tokens";

interface ButtonProps {
  title: string;
  onPress: () => void;
  disabled?: boolean;
  loading?: boolean;
  icon?: ReactNode;
  keepGreenWhenDisabled?: boolean;
}

export function PrimaryButton({ title, onPress, disabled, loading, icon, keepGreenWhenDisabled = false }: ButtonProps) {
  const inactive = disabled || loading;
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityState={{ disabled: inactive, busy: loading }}
      className="w-full flex-row items-center justify-center gap-2"
      onPress={onPress}
      disabled={inactive}
      style={({ pressed }) => ({
        minHeight: buttonSizes.height,
        borderRadius: radii.pill,
        opacity: pressed && !inactive ? 0.9 : 1,
        transform: [{ scale: pressed && !inactive ? 0.985 : 1 }],
        ...shadows.button,
        // The passenger Request ride action must remain visibly green.
        backgroundColor: keepGreenWhenDisabled ? "#078447" : inactive ? "#A3B1A9" : colors.green,
      })}
    >
      {loading ? <ActivityIndicator color={colors.white} /> : icon}
      <Text style={{ color: colors.white, fontFamily: typography.family.extraBold, fontSize: 14, letterSpacing: 0.1 }}>
        {loading ? "Please wait..." : title}
      </Text>
    </Pressable>
  );
}
