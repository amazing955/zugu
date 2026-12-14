import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Pressable, ScrollView, Text, View } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import { AppHeader } from "../../components/common/AppHeader";
import { AppCard } from "../../components/cards/AppCard";
import { AppIcon } from "../../components/common/Icon";
import { ErrorState } from "../../components/common/ErrorState";
import { colors, spacing, typography } from "../../theme/tokens";
import {
  getNotifications,
  markAllNotificationsRead,
  markNotificationRead,
} from "../../services/api/notifications";

const notificationKey = ["notifications", "list"];
const unreadKey = ["notifications", "unread-count"];

export default function NotificationsScreen() {
  const queryClient = useQueryClient();
  const notifications = useQuery({
    queryKey: notificationKey,
    queryFn: getNotifications,
    refetchInterval: 30_000,
  });
  const markAll = useMutation({
    mutationFn: markAllNotificationsRead,
    onSuccess: async () => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: notificationKey }),
        queryClient.invalidateQueries({ queryKey: unreadKey }),
      ]);
    },
  });
  const markOne = useMutation({
    mutationFn: markNotificationRead,
    onSuccess: async () => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: notificationKey }),
        queryClient.invalidateQueries({ queryKey: unreadKey }),
      ]);
    },
  });

  return (
    <SafeAreaView className="flex-1" style={{ backgroundColor: colors.background }} edges={["top"]}>
      <View className="px-5">
        <AppHeader
          title="Notifications"
          right={
            <Pressable
              accessibilityRole="button"
              disabled={markAll.isPending || !notifications.data?.some((item) => !item.is_read)}
              onPress={() => markAll.mutate()}
              style={{ paddingVertical: 8, opacity: markAll.isPending ? 0.5 : 1 }}
            >
              <Text style={styles.action}>Mark all read</Text>
            </Pressable>
          }
        />
      </View>
      {notifications.isError ? (
        <View className="p-5">
          <ErrorState
            title="Notifications unavailable"
            message={notifications.error.message}
            onRetry={() => void notifications.refetch()}
          />
        </View>
      ) : (
        <ScrollView
          contentContainerStyle={{ padding: spacing.lg, gap: spacing.md, paddingBottom: 30 }}
          showsVerticalScrollIndicator={false}
        >
          {notifications.isLoading ? (
            <Text style={styles.muted}>Loading your notifications...</Text>
          ) : null}
          {!notifications.isLoading && notifications.data?.length === 0 ? (
            <AppCard>
              <View className="items-center gap-3 py-8">
                <AppIcon name="bell" color={colors.green} size={34} />
                <Text style={styles.title}>You’re all caught up</Text>
                <Text style={styles.muted}>Ride updates and safety alerts will appear here.</Text>
              </View>
            </AppCard>
          ) : null}
          {notifications.data?.map((item) => (
            <Pressable
              key={item.id}
              accessibilityRole="button"
              accessibilityLabel={`${item.title}. ${item.is_read ? "Read" : "Unread"}`}
              onPress={() => {
                if (!item.is_read) markOne.mutate(item.id);
              }}
            >
              <AppCard style={{ backgroundColor: item.is_read ? colors.white : "#F1F8F3" }}>
                <View className="flex-row items-start gap-3">
                  <View style={styles.iconCircle}>
                    <AppIcon
                      name={item.notification_type.startsWith("TRIP") || item.notification_type === "RIDER_ARRIVED" ? "bike" : "bell"}
                      color={colors.green}
                      size={20}
                    />
                  </View>
                  <View className="flex-1 gap-1">
                    <View className="flex-row items-start justify-between gap-2">
                      <Text style={styles.title}>{item.title}</Text>
                      {!item.is_read ? <View style={styles.unreadDot} /> : null}
                    </View>
                    <Text style={styles.message}>{item.message}</Text>
                    <Text style={styles.muted}>{new Date(item.created_at).toLocaleString()}</Text>
                  </View>
                </View>
              </AppCard>
            </Pressable>
          ))}
        </ScrollView>
      )}
    </SafeAreaView>
  );
}

const styles = {
  action: { color: colors.green, fontFamily: typography.family.bold, fontSize: 11 },
  title: { color: colors.text, fontFamily: typography.family.extraBold, fontSize: 14 },
  message: { color: colors.muted, fontFamily: typography.family.medium, fontSize: 12, lineHeight: 18 },
  muted: { color: colors.muted, fontFamily: typography.family.medium, fontSize: 10, lineHeight: 16 },
  iconCircle: { width: 42, height: 42, borderRadius: 15, backgroundColor: colors.greenLight, alignItems: "center" as const, justifyContent: "center" as const },
  unreadDot: { width: 8, height: 8, borderRadius: 4, backgroundColor: colors.green, marginTop: 4 },
};
