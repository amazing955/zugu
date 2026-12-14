import { ActivityIndicator, Text, View } from "react-native";
import { colors, typography } from "../../theme/tokens";

export function LoadingIndicator({ label = "Loading ZUGU..." }: { label?: string }) {
  return (
    <View className="flex-1 items-center justify-center gap-3 bg-zugu-background">
      <ActivityIndicator size="large" color={colors.blue} />
      <Text style={{ color: colors.muted, fontFamily: typography.family.medium }}>{label}</Text>
    </View>
  );
}
