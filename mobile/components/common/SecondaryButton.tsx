import { Pressable, Text } from "react-native";
import { buttonSizes, colors, radii, typography } from "../../theme/tokens";

export function SecondaryButton({
  title,
  onPress,
  disabled = false,
}: {
  title: string;
  onPress: () => void;
  disabled?: boolean;
}) {
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityState={{ disabled }}
      disabled={disabled}
      onPress={onPress}
      className="w-full items-center justify-center"
      style={({ pressed }) => ({
        minHeight: buttonSizes.height,
        borderRadius: radii.md,
        backgroundColor: disabled ? "#A3B1A9" : pressed ? colors.darkBlue : colors.green,
        borderWidth: 1,
        borderColor: disabled ? "#A3B1A9" : colors.green,
        opacity: disabled ? 0.55 : 1,
        transform: [{ scale: pressed && !disabled ? 0.99 : 1 }],
      })}
    >
      <Text style={{ color: colors.white, fontFamily: typography.family.extraBold, fontSize: 13 }}>
        {title}
      </Text>
    </Pressable>
  );
}
