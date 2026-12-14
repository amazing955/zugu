import { Text, View } from "react-native";
import { PrimaryButton } from "./PrimaryButton";
import { colors, spacing, typography } from "../../theme/tokens";

export function ErrorState({
  title = "Something went wrong",
  message,
  onRetry,
}: {
  title?: string;
  message: string;
  onRetry?: () => void;
}) {
  return (
    <View className="items-center gap-3 px-6 py-8">
      <Text style={{ color: colors.red, fontFamily: typography.family.bold, fontSize: 18 }}>
        {title}
      </Text>
      <Text
        style={{
          color: colors.muted,
          fontFamily: typography.family.regular,
          fontSize: 14,
          textAlign: "center",
          marginBottom: spacing.sm,
        }}
      >
        {message}
      </Text>
      {onRetry ? <PrimaryButton title="Try again" onPress={onRetry} /> : null}
    </View>
  );
}
