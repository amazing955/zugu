import { Text, View } from "react-native";
import { StatusBar } from "expo-status-bar";
import { BrandLogo } from "./BrandLogo";
import { typography } from "../../theme/tokens";

export function AppSplash({ message }: { message?: string }) {
  return (
    <View className="flex-1 items-center justify-center bg-zugu-blue px-8">
      <StatusBar style="light" />
      <BrandLogo inverse size={52} />
      <Text
        style={{
          color: "#FFFFFF",
          fontFamily: typography.family.semiBold,
          fontSize: 13,
          marginTop: 16,
          opacity: 0.88,
        }}
      >
        {message ?? "Moving safely with ZUGU"}
      </Text>
      {!message ? (
        <View
          style={{
            width: 32,
            height: 3,
            borderRadius: 2,
            backgroundColor: "rgba(255,255,255,0.65)",
            marginTop: 30,
          }}
        />
      ) : null}
    </View>
  );
}
