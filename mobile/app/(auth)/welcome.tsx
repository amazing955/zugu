import { Image, Pressable, ScrollView, Text, View } from "react-native";
import { StatusBar } from "expo-status-bar";
import { router } from "expo-router";
import { SafeAreaView } from "react-native-safe-area-context";
import { BrandLogo } from "../../components/common/BrandLogo";
import { colors, radii, spacing, typography } from "../../theme/tokens";

const HERO_PHOTO = "https://images.unsplash.com/photo-1667844141318-ee2ba9d088d6?crop=entropy&cs=tinysrgb&fit=crop&fm=jpg&q=85&w=900";

export default function WelcomeScreen() {
  return (
    <View className="flex-1" style={{ backgroundColor: colors.white }}>
      <StatusBar style="light" />
      <ScrollView bounces={false} contentContainerStyle={{ flexGrow: 1, paddingBottom: 28 }}>
        <View className="px-5 pb-7 pt-3" style={{ minHeight: 390, backgroundColor: colors.green, borderBottomLeftRadius: 34, borderBottomRightRadius: 34 }}>
          <SafeAreaView edges={["top"]}>
            <BrandLogo inverse size={42} />
          </SafeAreaView>
          <View className="mt-6 overflow-hidden" style={{ height: 225, borderRadius: radii.xl, backgroundColor: "#0A6C3D" }}>
            <Image source={{ uri: HERO_PHOTO }} accessibilityLabel="Boda boda riders in Uganda" resizeMode="cover" style={{ width: "100%", height: "100%", opacity: 0.86 }} />
            <View style={{ position: "absolute", left: 14, bottom: 14, borderRadius: 99, backgroundColor: "rgba(13,29,53,0.78)", paddingHorizontal: 12, paddingVertical: 8 }}>
              <Text style={{ color: colors.white, fontFamily: typography.family.bold, fontSize: 10 }}>Your journey. Your opportunity.</Text>
            </View>
          </View>
        </View>
        <View className="gap-4 px-5 pt-7">
          <Text style={{ color: colors.blue, fontFamily: typography.family.extraBold, fontSize: 10, letterSpacing: 1.5 }}>HOIMA CITY, UGANDA</Text>
          <Text style={{ color: colors.ink, fontFamily: typography.family.extraBold, fontSize: 30, lineHeight: 38, letterSpacing: -0.8 }}>Move safely with ZUGU.</Text>
          <Text style={{ color: colors.muted, fontFamily: typography.family.medium, fontSize: 13, lineHeight: 21 }}>Book a ride, travel with confidence, or join our rider network and grow your income.</Text>
          <View style={{ gap: 12, marginTop: spacing.lg }}>
            <Pressable
              accessibilityRole="button"
              onPress={() => router.push("/(auth)/register")}
              style={{ minHeight: 54, width: "100%", alignItems: "center", justifyContent: "center", borderRadius: radii.pill, backgroundColor: "#078447", borderWidth: 1, borderColor: "#078447", elevation: 4 }}
            >
              <Text style={{ color: colors.white, fontFamily: typography.family.extraBold, fontSize: 14 }}>Register</Text>
            </Pressable>
            <Pressable
              accessibilityRole="button"
              onPress={() => router.push("/(auth)/login")}
              style={{ minHeight: 54, width: "100%", alignItems: "center", justifyContent: "center", borderRadius: radii.pill, backgroundColor: "#078447", borderWidth: 1, borderColor: "#078447", elevation: 4 }}
            >
              <Text style={{ color: colors.white, fontFamily: typography.family.extraBold, fontSize: 14 }}>Login</Text>
            </Pressable>
          </View>
          <View className="flex-row items-center justify-center gap-2" style={{ marginTop: 8 }}>
            <Text style={{ color: colors.muted, fontFamily: typography.family.medium, fontSize: 10 }}>Safety built into every trip</Text>
          </View>
        </View>
      </ScrollView>
    </View>
  );
}
