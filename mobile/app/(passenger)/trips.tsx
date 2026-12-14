import { View } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import { AppHeader } from "../../components/common/AppHeader";
import { PassengerTripsPanel } from "../../components/trips/PassengerTripsPanel";

export default function PassengerTripsScreen() {
  return (
    <SafeAreaView className="flex-1 bg-zugu-background" edges={["top"]}>
      <View className="px-5">
        <AppHeader title="Ride History" />
      </View>
      <PassengerTripsPanel />
    </SafeAreaView>
  );
}
