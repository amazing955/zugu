import { Text, View } from "react-native";
import { AppIcon } from "../common/Icon";
import { colors, radii, typography } from "../../theme/tokens";

export function MapPreview({ label }: { label: string }) {
  return (
    <View
      accessibilityLabel={`${label} map preview`}
      className="flex-1 items-center justify-center overflow-hidden"
      style={{ backgroundColor: "#DCE7E8" }}
    >
      <View
        className="absolute"
        style={{
          width: "120%",
          height: 34,
          backgroundColor: "#F8FAFC",
          transform: [{ rotate: "-16deg" }],
        }}
      />
      <View
        className="absolute"
        style={{
          width: 30,
          height: "130%",
          backgroundColor: "#F8FAFC",
          transform: [{ rotate: "24deg" }],
        }}
      />
      <View
        className="absolute"
        style={{
          width: "110%",
          height: 13,
          backgroundColor: "#CEDDDA",
          transform: [{ rotate: "9deg" }],
          top: "68%",
        }}
      />
      <View
        className="absolute items-center justify-center"
        style={{
          width: 46,
          height: 46,
          borderRadius: radii.pill,
          backgroundColor: colors.blue,
          borderWidth: 5,
          borderColor: colors.white,
          shadowColor: colors.text,
          shadowOpacity: 0.18,
          shadowRadius: 8,
          elevation: 3,
        }}
      >
        <AppIcon name="pin" size={19} color={colors.white} />
      </View>
      <View
        className="absolute bottom-3 left-3 px-3 py-2"
        style={{ borderRadius: radii.sm, backgroundColor: "rgba(255,255,255,0.94)" }}
      >
        <Text style={{ color: colors.darkBlue, fontFamily: typography.family.bold, fontSize: 11 }}>
          Hoima City · {label}
        </Text>
      </View>
      <View className="absolute right-[20%] top-[24%]">
        <AppIcon name="bike" size={23} color={colors.darkBlue} />
      </View>
    </View>
  );
}
