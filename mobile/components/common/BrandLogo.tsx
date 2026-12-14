import { Text, View } from "react-native";
import Svg, { Path, Rect } from "react-native-svg";
import { colors, typography } from "../../theme/tokens";

export function BrandLogo({ inverse = false, size = 44 }: { inverse?: boolean; size?: number }) {
  const tileColor = inverse ? colors.white : colors.green;
  const markColor = inverse ? colors.green : colors.white;

  return (
    <View className="flex-row items-center gap-2.5">
      <Svg width={size} height={size} viewBox="0 0 44 44">
        <Rect width="44" height="44" rx="13" fill={tileColor} />
        <Path
          d="M11 13h22L20 31h13"
          fill="none"
          stroke={markColor}
          strokeWidth="6"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </Svg>
      <Text
        style={{
          color: inverse ? colors.white : colors.darkBlue,
          fontFamily: typography.family.extraBold,
          fontSize: 20,
          letterSpacing: 2,
        }}
      >
        ZUGU
      </Text>
    </View>
  );
}
