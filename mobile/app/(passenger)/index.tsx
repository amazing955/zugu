import { StatusBar } from "expo-status-bar";
import { SafeAreaView } from "react-native-safe-area-context";
import { PassengerBookingCard } from "../../components/trips/PassengerBookingCard";

export default function PassengerDashboard() {
  return (
    <SafeAreaView className="flex-1 bg-zugu-background" edges={["top"]}>
      <StatusBar style="dark" />
      <PassengerBookingCard />
    </SafeAreaView>
  );
}
