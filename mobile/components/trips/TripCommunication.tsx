import { useState } from "react";
import { Linking, Modal, Pressable, ScrollView, Text, TextInput, View } from "react-native";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { Trip } from "../../services/api/trips";
import { getTripChat, sendTripMessage } from "../../services/api/trips";
import { colors, typography } from "../../theme/tokens";

type ViewerRole = "PASSENGER" | "RIDER";

export function TripCommunication({ trip, viewerRole }: { trip: Trip; viewerRole: ViewerRole }) {
  const [chatOpen, setChatOpen] = useState(false);
  const [draft, setDraft] = useState("");
  const queryClient = useQueryClient();
  const chatKey = ["trips", trip.trip_id, "chat"] as const;
  const chatQuery = useQuery({
    queryKey: chatKey,
    queryFn: () => getTripChat(trip.trip_id),
    enabled: chatOpen,
    refetchInterval: chatOpen ? 3000 : false,
  });
  const sendMutation = useMutation({
    mutationFn: (body: string) => sendTripMessage(trip.trip_id, body),
    onSuccess: async () => {
      setDraft("");
      await queryClient.invalidateQueries({ queryKey: chatKey });
    },
  });

  const phone = viewerRole === "PASSENGER" ? trip.rider_phone : trip.passenger_phone;
  const canCall = Boolean(
    phone && phone.trim() && ["ACCEPTED", "ARRIVED", "IN_PROGRESS"].includes(trip.status),
  );
  const canChat = trip.status !== "REQUESTED" && trip.status !== "EXPIRED";

  async function callOtherPerson() {
    if (!phone) return;
    const sanitized = phone.replace(/[^+\d]/g, "");
    if (sanitized) await Linking.openURL(`tel:${sanitized}`).catch(() => undefined);
  }

  function sendMessage() {
    const message = draft.trim();
    if (!message || sendMutation.isPending || !chatQuery.data?.can_send) return;
    sendMutation.mutate(message);
  }

  return (
    <>
      <View style={{ flexDirection: "row", gap: 10 }}>
        <Pressable
          accessibilityRole="button"
          accessibilityLabel={viewerRole === "PASSENGER" ? "Call rider" : "Call passenger"}
          disabled={!canCall}
          onPress={() => void callOtherPerson()}
          style={({ pressed }) => ({
            flex: 1, minHeight: 48, borderRadius: 999, alignItems: "center", justifyContent: "center",
            backgroundColor: canCall ? "#078447" : colors.border, opacity: pressed ? 0.82 : 1,
          })}
        >
          <Text style={{ color: colors.white, fontFamily: typography.family.extraBold, fontSize: 13 }}>
            ☎  {viewerRole === "PASSENGER" ? "Call rider" : "Call passenger"}
          </Text>
        </Pressable>
        <Pressable
          accessibilityRole="button"
          accessibilityLabel="Open trip chat"
          disabled={!canChat}
          onPress={() => setChatOpen(true)}
          style={({ pressed }) => ({
            flex: 1, minHeight: 48, borderRadius: 999, alignItems: "center", justifyContent: "center",
            backgroundColor: canChat ? "#078447" : colors.border, opacity: pressed ? 0.82 : 1,
          })}
        >
          <Text style={{ color: colors.white, fontFamily: typography.family.extraBold, fontSize: 13 }}>
            Chat
          </Text>
        </Pressable>
      </View>

      <Modal visible={chatOpen} animationType="slide" presentationStyle="pageSheet" onRequestClose={() => setChatOpen(false)}>
        <View style={{ flex: 1, backgroundColor: colors.background, paddingTop: 18 }}>
          <View style={{ paddingHorizontal: 18, paddingBottom: 14, borderBottomWidth: 1, borderBottomColor: colors.border, flexDirection: "row", alignItems: "center", justifyContent: "space-between" }}>
            <View>
              <Text style={{ color: colors.text, fontFamily: typography.family.extraBold, fontSize: 18 }}>Trip chat</Text>
              <Text style={{ color: colors.muted, fontFamily: typography.family.medium, fontSize: 11, marginTop: 3 }}>{trip.trip_id}</Text>
            </View>
            <Pressable onPress={() => setChatOpen(false)} accessibilityRole="button" accessibilityLabel="Close chat" style={{ padding: 10 }}>
              <Text style={{ color: colors.green, fontFamily: typography.family.extraBold }}>Close</Text>
            </Pressable>
          </View>

          {chatQuery.isLoading ? (
            <Text style={{ padding: 20, color: colors.muted }}>Loading messages...</Text>
          ) : chatQuery.isError ? (
            <View style={{ padding: 20, gap: 10 }}>
              <Text style={{ color: colors.red }}>Could not load this conversation.</Text>
              <Pressable onPress={() => void chatQuery.refetch()}><Text style={{ color: colors.green }}>Try again</Text></Pressable>
            </View>
          ) : (
            <ScrollView style={{ flex: 1 }} contentContainerStyle={{ padding: 16, gap: 10 }} keyboardShouldPersistTaps="handled">
              {(chatQuery.data?.messages ?? []).map((message) => {
                const mine = message.sender_role === viewerRole;
                return (
                  <View key={message.id} style={{ alignSelf: mine ? "flex-end" : "flex-start", maxWidth: "84%", gap: 3 }}>
                    <View style={{ paddingHorizontal: 14, paddingVertical: 10, borderRadius: 17, backgroundColor: mine ? colors.green : colors.white, borderWidth: mine ? 0 : 1, borderColor: colors.border }}>
                      <Text style={{ color: mine ? colors.white : colors.text, fontFamily: typography.family.medium, fontSize: 13, lineHeight: 19 }}>{message.body}</Text>
                    </View>
                    <Text style={{ color: colors.muted, fontSize: 9, alignSelf: mine ? "flex-end" : "flex-start" }}>
                      {mine ? "You" : message.sender_name} · {new Date(message.created_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}{mine && message.read_at ? " · Read" : ""}
                    </Text>
                  </View>
                );
              })}
              {!chatQuery.data?.messages.length ? (
                <Text style={{ color: colors.muted, textAlign: "center", marginTop: 24 }}>No messages yet. Say hello.</Text>
              ) : null}
              {!chatQuery.data?.can_send ? (
                <Text style={{ color: colors.muted, textAlign: "center", marginTop: 14 }}>This trip has ended. Chat is now read-only.</Text>
              ) : null}
              {sendMutation.isError ? <Text style={{ color: colors.red }}>{sendMutation.error.message}</Text> : null}
            </ScrollView>
          )}

          {chatQuery.data?.can_send ? (
            <View style={{ flexDirection: "row", alignItems: "center", gap: 8, padding: 12, paddingBottom: 20, borderTopWidth: 1, borderTopColor: colors.border }}>
              <TextInput
                value={draft}
                onChangeText={setDraft}
                placeholder="Write a message..."
                placeholderTextColor={colors.muted}
                maxLength={1000}
                multiline
                style={{ flex: 1, minHeight: 46, maxHeight: 100, borderRadius: 22, backgroundColor: colors.white, borderWidth: 1, borderColor: colors.border, paddingHorizontal: 15, paddingVertical: 11, color: colors.text, fontSize: 13 }}
              />
              <Pressable
                accessibilityRole="button"
                accessibilityLabel="Send message"
                disabled={!draft.trim() || sendMutation.isPending}
                onPress={sendMessage}
                style={{ minWidth: 58, height: 46, borderRadius: 23, backgroundColor: draft.trim() ? colors.green : colors.border, alignItems: "center", justifyContent: "center" }}
              >
                <Text style={{ color: colors.white, fontFamily: typography.family.extraBold, fontSize: 12 }}>{sendMutation.isPending ? "..." : "Send"}</Text>
              </Pressable>
            </View>
          ) : null}
        </View>
      </Modal>
    </>
  );
}
