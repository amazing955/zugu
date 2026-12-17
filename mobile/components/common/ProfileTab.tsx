import { router } from "expo-router";
import { useState } from "react";
import { Image, Pressable, ScrollView, Text, View } from "react-native";
import { StatusBar } from "expo-status-bar";
import { SafeAreaView } from "react-native-safe-area-context";
import * as ImagePicker from "expo-image-picker";
import { useQueryClient } from "@tanstack/react-query";
import { AppCard } from "../cards/AppCard";
import { AppHeader } from "./AppHeader";
import { BrandLogo } from "./BrandLogo";
import { ErrorState } from "./ErrorState";
import { PrimaryButton } from "./PrimaryButton";
import { SecondaryButton } from "./SecondaryButton";
import { StatusBadge } from "./StatusBadge";
import { useCurrentUser } from "../../hooks/useCurrentUser";
import { changePassword, updateCurrentUser } from "../../services/api/auth";
import type { UploadFile } from "../../services/api/uploads";
import { useAuthStore } from "../../store/authStore";
import { TextInputField } from "./TextInputField";
import { PassengerProfileSection } from "../profile/PassengerProfileSection";
import { RiderProfileSection } from "../profile/RiderProfileSection";
import { colors, spacing, typography } from "../../theme/tokens";

export function ProfileTab() {
  const queryClient = useQueryClient();
  const user = useAuthStore((state) => state.user);
  const logout = useAuthStore((state) => state.logout);
  const [logoutError, setLogoutError] = useState<string | null>(null);
  const [formError, setFormError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [editingProfile, setEditingProfile] = useState(false);
  const [changingPassword, setChangingPassword] = useState(false);
  const [email, setEmail] = useState("");
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [saving, setSaving] = useState(false);
  const profileQuery = useCurrentUser();

  async function updatePhoto() {
    try {
      const selection = await ImagePicker.launchImageLibraryAsync({
        mediaTypes: ["images"],
        allowsEditing: true,
        quality: 0.85,
      });
      if (selection.canceled) return;
      const asset = selection.assets[0];
      if (!asset) return;
      const photo: UploadFile = {
        uri: asset.uri,
        name: asset.fileName || "profile.jpg",
        type: asset.mimeType || "image/jpeg",
        webFile: asset.file,
      };
      setSaving(true);
      setFormError(null);
      setNotice(null);
      const updatedUser = await updateCurrentUser({ profile_photo: photo });
      queryClient.setQueryData(["account", "current-user"], updatedUser);
      setNotice("Profile photo updated.");
    } catch (error) {
      setFormError(error instanceof Error ? error.message : "Could not update your photo.");
    } finally {
      setSaving(false);
    }
  }

  function beginEditingProfile() {
    setEmail(profileQuery.data?.email ?? "");
    setFormError(null);
    setNotice(null);
    setEditingProfile(true);
    setChangingPassword(false);
  }

  async function saveProfile() {
    setFormError(null);
    setNotice(null);
    if (email && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) {
      setFormError("Enter a valid email address.");
      return;
    }

    setSaving(true);
    try {
      const updatedUser = await updateCurrentUser({ email: email.trim() });
      queryClient.setQueryData(["account", "current-user"], updatedUser);
      setEditingProfile(false);
      setNotice("Your account details were updated.");
    } catch (error) {
      setFormError(error instanceof Error ? error.message : "Could not update your account.");
    } finally {
      setSaving(false);
    }
  }

  async function savePassword() {
    setFormError(null);
    setNotice(null);
    if (!currentPassword || !newPassword || !confirmPassword) {
      setFormError("Complete all password fields.");
      return;
    }
    if (newPassword !== confirmPassword) {
      setFormError("The new passwords do not match.");
      return;
    }

    setSaving(true);
    try {
      await changePassword({
        current_password: currentPassword,
        new_password: newPassword,
        confirm_password: confirmPassword,
      });
      await logout();
      router.replace("/(auth)/welcome");
    } catch (error) {
      setFormError(error instanceof Error ? error.message : "Could not change your password.");
    } finally {
      setSaving(false);
    }
  }

  async function signOut() {
    setLogoutError(null);
    try {
      await logout();
    } catch (error) {
      setLogoutError(error instanceof Error ? error.message : "Could not contact the server to log out.");
    } finally {
      router.replace("/(auth)/welcome");
    }
  }

  return (
    <SafeAreaView className="flex-1 bg-zugu-background" edges={["top"]}>
      <StatusBar style="dark" />
      <View className="px-5">
        <AppHeader title="My profile" right={<BrandLogo size={34} />} />
      </View>
      <ScrollView contentContainerStyle={{ padding: spacing.lg, gap: spacing.md }}>
        <AppCard>
          <View className="flex-row items-center gap-3">
            {profileQuery.data?.profile_photo ? (
              <Image source={{ uri: profileQuery.data.profile_photo }} className="h-14 w-14 rounded-full" />
            ) : (
              <View className="h-14 w-14 items-center justify-center rounded-full bg-zugu-light">
                <Text style={{ color: colors.blue, fontFamily: typography.family.extraBold, fontSize: 20 }}>
                  {(profileQuery.data?.username ?? user?.username ?? "Z").charAt(0).toUpperCase()}
                </Text>
              </View>
            )}
            <View className="flex-1">
              <Text style={{ color: colors.text, fontFamily: typography.family.extraBold, fontSize: 17 }}>
              {profileQuery.data?.username ?? user?.username ?? "ZUGU user"}
              </Text>
              <Text style={{ color: colors.muted, fontFamily: typography.family.medium, fontSize: 12 }}>
                {profileQuery.data?.email || "No email added"}
              </Text>
            </View>
            <StatusBadge label={user?.role === "RIDER" ? "Rider" : "Passenger"} tone="blue" />
          </View>
        </AppCard>

        {profileQuery.isLoading ? (
          <AppCard>
            <Text style={{ color: colors.muted, fontFamily: typography.family.medium, fontSize: 13 }}>
              Loading account details...
            </Text>
          </AppCard>
        ) : null}
        {profileQuery.isError ? (
          <ErrorState
            title="Could not refresh profile"
            message={profileQuery.error instanceof Error ? profileQuery.error.message : "Please try again."}
            onRetry={() => void profileQuery.refetch()}
          />
        ) : null}
        {logoutError ? <ErrorState title="Signed out locally" message={logoutError} /> : null}
        {formError ? <ErrorState title="Could not save changes" message={formError} /> : null}
        {notice ? (
          <Text style={{ color: colors.green, fontFamily: typography.family.semiBold, fontSize: 13 }}>
            {notice}
          </Text>
        ) : null}

        <AppCard>
          <Text style={{ color: colors.text, fontFamily: typography.family.extraBold, fontSize: 15 }}>
            Account information
          </Text>
          <View className="mt-4 gap-3">
            <ProfileRow label="Phone number" value={profileQuery.data?.phone_number || "Not set"} />
            <ProfileRow label="Role" value={user?.role === "RIDER" ? "Rider" : "Passenger"} />
            <ProfileRow label="Phone verification" value={user?.is_verified ? "Verified" : "Not verified"} />
          </View>
        </AppCard>

        <Pressable
          accessibilityRole="button"
          disabled={saving}
          onPress={() => void updatePhoto()}
          className="items-center py-1"
        >
          <Text style={{ color: colors.blue, fontFamily: typography.family.bold, fontSize: 12 }}>
            {saving ? "Uploading photo..." : "Update profile photo"}
          </Text>
        </Pressable>

        {user?.role === "PASSENGER" ? <PassengerProfileSection /> : null}
        {user?.role === "RIDER" ? <RiderProfileSection /> : null}

        {editingProfile ? (
          <AppCard>
            <Text style={{ color: colors.text, fontFamily: typography.family.extraBold, fontSize: 15 }}>
              Edit account
            </Text>
            <View className="mt-4 gap-4">
              <TextInputField
                label="Email"
                placeholder="name@example.com"
                value={email}
                onChangeText={setEmail}
                keyboardType="email-address"
                autoComplete="email"
                textContentType="emailAddress"
              />
              <Text style={{ color: colors.muted, fontFamily: typography.family.medium, fontSize: 11, lineHeight: 16 }}>
                Phone number changes are not offered here because the backend does not provide a verification flow for an updated number.
              </Text>
              <PrimaryButton title="Save changes" onPress={() => void saveProfile()} loading={saving} />
              <SecondaryButton title="Cancel" onPress={() => setEditingProfile(false)} disabled={saving} />
            </View>
          </AppCard>
        ) : (
          <GreenActionButton title="Edit account details" onPress={beginEditingProfile} />
        )}

        {changingPassword ? (
          <AppCard>
            <Text style={{ color: colors.text, fontFamily: typography.family.extraBold, fontSize: 15 }}>
              Change password
            </Text>
            <View className="mt-4 gap-4">
              <TextInputField
                label="Current password"
                value={currentPassword}
                onChangeText={setCurrentPassword}
                secureTextEntry
                autoComplete="password"
                textContentType="password"
              />
              <TextInputField
                label="New password"
                value={newPassword}
                onChangeText={setNewPassword}
                secureTextEntry
                autoComplete="password"
                textContentType="newPassword"
              />
              <TextInputField
                label="Confirm new password"
                value={confirmPassword}
                onChangeText={setConfirmPassword}
                secureTextEntry
                autoComplete="password"
                textContentType="newPassword"
              />
              <PrimaryButton title="Update password" onPress={() => void savePassword()} loading={saving} />
              <SecondaryButton title="Cancel" onPress={() => setChangingPassword(false)} disabled={saving} />
            </View>
          </AppCard>
        ) : (
          <GreenActionButton
            title="Change password"
            onPress={() => {
              setFormError(null);
              setNotice(null);
              setChangingPassword(true);
              setEditingProfile(false);
            }}
          />
        )}

        <GreenActionButton title="Log out" onPress={() => void signOut()} />
        <Text
          style={{
            color: colors.muted,
            fontFamily: typography.family.medium,
            fontSize: 11,
            lineHeight: 17,
            textAlign: "center",
          }}
        >
          Password updates sign you out when complete. Your next sign-in must use the new password.
        </Text>
      </ScrollView>
    </SafeAreaView>
  );
}

function ProfileRow({ label, value }: { label: string; value: string }) {
  return (
    <View className="flex-row items-center justify-between">
      <Text style={{ color: colors.muted, fontFamily: typography.family.medium, fontSize: 12 }}>
        {label}
      </Text>
      <Text style={{ color: colors.text, fontFamily: typography.family.semiBold, fontSize: 12 }}>
        {value}
      </Text>
    </View>
  );
}


function GreenActionButton({
  title,
  onPress,
  disabled = false,
}: {
  title: string;
  onPress: () => void;
  disabled?: boolean;
}) {
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={title}
      accessibilityState={{ disabled }}
      onPress={onPress}
      disabled={disabled}
      style={({ pressed }) => ({
        minHeight: 50,
        width: "100%",
        alignItems: "center",
        justifyContent: "center",
        borderRadius: 999,
        backgroundColor: "#078447",
        borderWidth: 1,
        borderColor: "#078447",
        elevation: 3,
        opacity: disabled ? 0.65 : pressed ? 0.88 : 1,
      })}
    >
      <Text style={{ color: colors.white, fontFamily: typography.family.extraBold, fontSize: 13 }}>
        {title}
      </Text>
    </Pressable>
  );
}
