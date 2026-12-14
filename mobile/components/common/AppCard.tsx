import type { ReactNode } from "react";
import { View, type StyleProp, type ViewStyle } from "react-native";
import { colors, radii, shadows, spacing } from "../../theme/tokens";

export function AppCard({
  children,
  style,
  padded = true,
}: {
  children: ReactNode;
  style?: StyleProp<ViewStyle>;
  padded?: boolean;
}) {
  return (
    <View
      style={[
        {
          borderRadius: radii.lg,
          padding: padded ? spacing.lg : 0,
          backgroundColor: colors.white,
          borderWidth: 1,
          borderColor: "#EDF1F6",
          ...shadows.card,
        },
        style,
      ]}
    >
      {children}
    </View>
  );
}
