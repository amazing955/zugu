import { Pressable, Text, View } from "react-native";
import { AppIcon } from "../common/Icon";
import { colors, typography } from "../../theme/tokens";

const tabLabels: Record<string, string> = {
  index: "Home",
  trips: "History",
  notifications: "Alerts",
  profile: "Profile",
};

const tabIcons: Record<string, "home" | "rides" | "profile" | "bell"> = {
  index: "home",
  trips: "rides",
  notifications: "bell",
  profile: "profile",
};

interface TabRoute {
  key: string;
  name: string;
}

interface BottomNavigationProps {
  state: {
    index: number;
    routes: TabRoute[];
  };
  navigateToTab?: (routeKey: string) => void;
}

export function BottomNavigation({ state, navigateToTab }: BottomNavigationProps) {
  return (
    <View
      className="flex-row items-center justify-around bg-white px-4 pt-2"
      style={{
        minHeight: 76,
        borderTopColor: colors.border,
        borderTopWidth: 1,
        paddingBottom: 9,
      }}
    >
      {state.routes.map((route, index) => {
        const focused = state.index === index;
        const color = focused ? colors.green : "#9AA3AD";
        const label = tabLabels[route.name] ?? route.name;
        const icon = tabIcons[route.name];
        return (
          <Pressable
            key={route.key}
            accessibilityRole="button"
            accessibilityState={focused ? { selected: true } : {}}
            accessibilityLabel={label}
            onPress={() => navigateToTab?.(route.key)}
            style={({ pressed }) => ({
              minWidth: 64,
              minHeight: 54,
              alignItems: "center",
              justifyContent: "center",
              gap: 4,
              borderRadius: 18,
              backgroundColor: focused ? colors.greenLight : "transparent",
              opacity: pressed ? 0.75 : 1,
            })}
          >
            {icon ? <AppIcon name={icon} color={color} size={21} /> : null}
            <Text style={{ color, fontFamily: focused ? typography.family.extraBold : typography.family.semiBold, fontSize: 10 }}>
              {label}
            </Text>
          </Pressable>
        );
      })}
    </View>
  );
}
