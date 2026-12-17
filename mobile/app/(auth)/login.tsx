import { useState } from "react";
import { KeyboardAvoidingView, Platform, Pressable, ScrollView, Text, View } from "react-native";
import { StatusBar } from "expo-status-bar";
import { router } from "expo-router";
import { SafeAreaView } from "react-native-safe-area-context";
import { AppCard } from "../../components/cards/AppCard";
import { BrandLogo } from "../../components/common/BrandLogo";
import { ErrorState } from "../../components/common/ErrorState";
import { TextInputField } from "../../components/common/TextInputField";
import { useAuthStore } from "../../store/authStore";
import { ApiError } from "../../services/api/client";
import { colors, radii, spacing, typography } from "../../theme/tokens";

export default function LoginScreen() {
  const login = useAuthStore((state) => state.login);
  const isLoading = useAuthStore((state) => state.isLoading);
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);

  async function submit() {
    setError(null);
    if (!username.trim() || !password) {
      setError("Enter your phone number or username and password to continue.");
      return;
    }
    try {
      await login(username.trim(), password);
      // The root route reads the authenticated role returned by the server.
      router.replace("/");
    } catch (requestError) {
      setError(requestError instanceof ApiError ? requestError.message : "Unable to log in. Check your connection and try again.");
    }
  }

  return (
    <SafeAreaView className="flex-1 bg-zugu-background" edges={["top", "bottom"]}>
      <StatusBar style="dark" />
      <View style={{ backgroundColor: colors.green, minHeight: 190, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.lg, paddingVertical: spacing.xl }}>
        <BrandLogo inverse size={54} />
        <Text style={{ color: colors.white, fontFamily: typography.family.semiBold, fontSize: 14, marginTop: spacing.sm }}>Your Safe Ride, Anytime.</Text>
      </View>
      <KeyboardAvoidingView className="flex-1" behavior={Platform.OS === "ios" ? "padding" : undefined}>
        <ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={{ flexGrow: 1, alignItems: "center", justifyContent: "center", padding: spacing.lg, paddingBottom: spacing.xxxl }}>
          <View style={{ width: "100%", maxWidth: 480 }}>
            <AppCard style={{ borderRadius: radii.xl, padding: spacing.xxl }}>
              <View className="items-center">
                <Text style={{ color: colors.text, fontFamily: typography.family.extraBold, fontSize: 28, marginTop: spacing.md, textAlign: "center" }}>Welcome back</Text>
                <Text style={{ color: colors.muted, fontFamily: typography.family.medium, fontSize: 14, lineHeight: 21, marginTop: spacing.xs, textAlign: "center" }}>Enter your ZUGU credentials. We’ll take you to your passenger or rider workspace automatically.</Text>
              </View>
              <View style={{ gap: spacing.lg, marginTop: spacing.xxl }}>
                <TextInputField label="Phone number or username" placeholder="e.g. 07... or your username" value={username} onChangeText={setUsername} autoComplete="username" textContentType="username" />
                <TextInputField label="Password" placeholder="Your password" value={password} onChangeText={setPassword} secureTextEntry autoComplete="password" textContentType="password" />
                {error ? <ErrorState title="Could not log in" message={error} /> : null}
                <Pressable
                  accessibilityRole="button"
                  accessibilityState={{ disabled: isLoading, busy: isLoading }}
                  disabled={isLoading}
                  onPress={() => void submit()}
                  style={{ minHeight: 54, width: "100%", alignItems: "center", justifyContent: "center", borderRadius: radii.pill, backgroundColor: "#078447", borderWidth: 1, borderColor: "#078447", elevation: 4, opacity: isLoading ? 0.75 : 1 }}
                >
                  <Text style={{ color: colors.white, fontFamily: typography.family.extraBold, fontSize: 14 }}>{isLoading ? "Please wait..." : "Login"}</Text>
                </Pressable>
              </View>
            </AppCard>
            <Text className="text-center" style={{ color: colors.muted, fontFamily: typography.family.medium, fontSize: 13, marginTop: spacing.lg }}>
              New to ZUGU? <Text accessibilityRole="button" onPress={() => router.push("/(auth)/register")} style={{ color: colors.blue, fontFamily: typography.family.bold }}>Register</Text>
            </Text>
          </View>
        </ScrollView>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}
