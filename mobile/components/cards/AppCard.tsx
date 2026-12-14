import type { ReactNode } from "react";
import { View, type StyleProp, type ViewStyle } from "react-native";
import { radii, shadows, spacing } from "../../theme/tokens";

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
      className="bg-white"
      style={[
        {
          borderRadius: radii.lg,
          padding: padded ? spacing.lg : 0,
          ...shadows.card,
        },
        style,
      ]}
    >
      {children}
    </View>
  );
}
