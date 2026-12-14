import { useEffect } from "react";
import { Stack } from "expo-router";
import { QueryClientProvider } from "@tanstack/react-query";
import * as SplashScreen from "expo-splash-screen";
import { useFonts } from "expo-font";
import {
  Manrope_400Regular,
  Manrope_500Medium,
  Manrope_600SemiBold,
  Manrope_700Bold,
  Manrope_800ExtraBold,
} from "@expo-google-fonts/manrope";
import { SafeAreaProvider } from "react-native-safe-area-context";
import { queryClient } from "../services/queryClient";
import { AppSplash } from "../components/common/AppSplash";
import { NotificationRealtime } from "../components/common/NotificationRealtime";
import "../services/location/riderBackgroundLocation";
import "../global.css";

void SplashScreen.preventAutoHideAsync();

export default function RootLayout() {
  const [fontsLoaded, fontError] = useFonts({
    Manrope_400Regular,
    Manrope_500Medium,
    Manrope_600SemiBold,
    Manrope_700Bold,
    Manrope_800ExtraBold,
  });

  useEffect(() => {
    if (fontsLoaded || fontError) void SplashScreen.hideAsync();
  }, [fontsLoaded, fontError]);

  if (!fontsLoaded && !fontError) return <AppSplash />;
  if (fontError) return <AppSplash message="Unable to load ZUGU fonts. Please restart the app." />;

  return (
    <SafeAreaProvider>
      <QueryClientProvider client={queryClient}>
        <NotificationRealtime />
        <Stack screenOptions={{ headerShown: false, contentStyle: { backgroundColor: "#EEF3F9" } }}>
          <Stack.Screen name="index" />
          <Stack.Screen name="(auth)" />
          <Stack.Screen name="(passenger)" />
          <Stack.Screen name="(rider)" />
        </Stack>
      </QueryClientProvider>
    </SafeAreaProvider>
  );
}
