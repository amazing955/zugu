import { View } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import { AppHeader } from "../../components/common/AppHeader";
import { RiderTripWorkflow } from "../../components/trips/RiderTripWorkflow";

export default function RiderTripsScreen() {
  return (
    <SafeAreaView className="flex-1 bg-zugu-background" edges={["top"]}>
      <View className="px-5">
        <AppHeader title="Rider activity" />
      </View>
      <RiderTripWorkflow />
    </SafeAreaView>
  );
}
