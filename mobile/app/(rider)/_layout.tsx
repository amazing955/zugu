import { Redirect, Tabs } from "expo-router";
import { BottomNavigation } from "../../components/navigation/BottomNavigation";
import { AppSplash } from "../../components/common/AppSplash";
import { useAuthStore } from "../../store/authStore";
import { colors } from "../../theme/tokens";

export default function RiderLayout() {
  const initialized = useAuthStore((state) => state.initialized);
  const user = useAuthStore((state) => state.user);

  if (!initialized) return <AppSplash />;
  if (!user) return <Redirect href="/(auth)/welcome" />;
  if (user.role !== "RIDER") return <Redirect href="/(passenger)" />;

  return (
    <Tabs
      tabBar={(props) => <BottomNavigation {...props} />}
      screenOptions={{
        headerShown: false,
        sceneStyle: { backgroundColor: colors.background },
      }}
    >
      <Tabs.Screen name="index" options={{ title: "Work" }} />
      <Tabs.Screen name="trips" options={{ title: "Rides" }} />
      <Tabs.Screen name="notifications" options={{ title: "Alerts" }} />
      <Tabs.Screen name="profile" options={{ title: "Profile" }} />
    </Tabs>
  );
}
