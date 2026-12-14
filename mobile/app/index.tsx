import { useEffect } from "react";
import { Redirect } from "expo-router";
import { View } from "react-native";
import { AppSplash } from "../components/common/AppSplash";
import { ErrorState } from "../components/common/ErrorState";
import { useAuthStore } from "../store/authStore";

export default function IndexRoute() {
  const initialized = useAuthStore((state) => state.initialized);
  const user = useAuthStore((state) => state.user);
  const initialize = useAuthStore((state) => state.initialize);
  const initializationError = useAuthStore((state) => state.initializationError);

  useEffect(() => {
    if (!initialized) void initialize();
  }, [initialized, initialize]);

  if (!initialized) return <AppSplash />;
  if (initializationError && !user) {
    return (
      <View className="flex-1 justify-center bg-zugu-background px-6">
        <ErrorState
          title="Could not restore your session"
          message={initializationError}
          onRetry={() => void initialize()}
        />
      </View>
    );
  }
  if (user?.role === "RIDER") return <Redirect href="/(rider)" />;
  if (user?.role === "PASSENGER") return <Redirect href="/(passenger)" />;
  return <Redirect href="/(auth)/welcome" />;
}
