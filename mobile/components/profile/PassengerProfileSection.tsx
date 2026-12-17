import { useState } from "react";
import { Alert, Pressable, Text, View } from "react-native";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AppCard } from "../cards/AppCard";
import { ErrorState } from "../common/ErrorState";
import { PrimaryButton } from "../common/PrimaryButton";
import { SecondaryButton } from "../common/SecondaryButton";
import { StatusBadge } from "../common/StatusBadge";
import { TextInputField } from "../common/TextInputField";
import { ApiError } from "../../services/api/client";
import * as passengerApi from "../../services/api/passengers";
import type {
  PassengerEmergencyContactFields,
  PassengerProfileFields,
} from "../../services/api/passengers";
import { tripQueryKeys } from "../../services/api/trips";
import { colors, spacing, typography } from "../../theme/tokens";

const PROFILE_KEY = ["passenger", "profile"];
const CONTACTS_KEY = ["passenger", "emergency-contacts"];
const GENDERS: PassengerProfileFields["gender"][] = [
  "MALE",
  "FEMALE",
  "OTHER",
  "PREFER_NOT_TO_SAY",
];

export function PassengerProfileSection() {
  const queryClient = useQueryClient();
  const [values, setValues] = useState<PassengerProfileFields>({
    date_of_birth: "",
    gender: "",
    address: "",
    district: "",
    sub_county: "",
    bio: "",
  });
  const [editing, setEditing] = useState(false);
  const [contact, setContact] = useState<PassengerEmergencyContactFields>({
    full_name: "",
    relationship: "",
    phone_number: "",
    email: "",
    is_primary: false,
  });
  const [editingContactId, setEditingContactId] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const profile = useQuery({ queryKey: PROFILE_KEY, queryFn: passengerApi.getPassengerProfile });
  const verification = useQuery({
    queryKey: ["passenger", "verification"],
    queryFn: passengerApi.getPassengerVerification,
    enabled: Boolean(profile.data),
  });
  const account = useQuery({
    queryKey: ["passenger", "account-status"],
    queryFn: passengerApi.getPassengerAccountStatus,
    enabled: Boolean(profile.data),
  });
  const contacts = useQuery({
    queryKey: CONTACTS_KEY,
    queryFn: passengerApi.getPassengerContacts,
    enabled: Boolean(profile.data),
  });

  function startProfileEdit() {
    setError(null);
    setNotice(null);
    setValues(profile.data ? {
      date_of_birth: profile.data.date_of_birth ?? "",
      gender: profile.data.gender,
      address: profile.data.address,
      district: profile.data.district,
      sub_county: profile.data.sub_county,
      bio: profile.data.bio,
    } : {
      date_of_birth: "",
      gender: "",
      address: "",
      district: "",
      sub_county: "",
      bio: "",
    });
    setEditing(true);
  }

  async function saveProfile() {
    setError(null);
    setNotice(null);
    if (!values.district.trim()) {
      setError("District is required.");
      return;
    }
    if (values.date_of_birth && !/^\d{4}-\d{2}-\d{2}$/.test(values.date_of_birth)) {
      setError("Enter date of birth as YYYY-MM-DD.");
      return;
    }

    setBusy(true);
    try {
      const payload = { ...values, district: values.district.trim(), date_of_birth: values.date_of_birth || null };
      if (profile.data) await passengerApi.updatePassengerProfile(payload);
      else await passengerApi.createPassengerProfile(payload);
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: PROFILE_KEY }),
        queryClient.invalidateQueries({ queryKey: ["passenger", "verification"] }),
        queryClient.invalidateQueries({ queryKey: ["passenger", "account-status"] }),
        queryClient.invalidateQueries({ queryKey: tripQueryKeys.passengerTrips }),
      ]);
      setEditing(false);
      setNotice("Passenger profile saved.");
    } catch (saveError) {
      setError(saveError instanceof Error ? saveError.message : "Could not save your profile.");
    } finally {
      setBusy(false);
    }
  }

  function resetContactForm() {
    setContact({ full_name: "", relationship: "", phone_number: "", email: "", is_primary: false });
    setEditingContactId(null);
  }

  function beginContactEdit(item: passengerApi.PassengerEmergencyContact) {
    setContact({
      full_name: item.full_name,
      relationship: item.relationship,
      phone_number: item.phone_number,
      email: item.email,
      is_primary: item.is_primary,
    });
    setEditingContactId(item.id);
  }

  async function saveContact() {
    setError(null);
    setNotice(null);
    if (!contact.full_name.trim() || !contact.relationship.trim()) {
      setError("Enter the contact’s name and relationship.");
      return;
    }
    const digits = contact.phone_number.replace(/\D/g, "");
    if (digits.length < 9 || digits.length > 15) {
      setError("Enter a valid contact phone number.");
      return;
    }
    if (contact.email && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(contact.email.trim())) {
      setError("Enter a valid contact email address.");
      return;
    }

    setBusy(true);
    try {
      if (editingContactId) {
        await passengerApi.updatePassengerContact(editingContactId, contact);
      } else {
        await passengerApi.createPassengerContact(contact);
      }
      await queryClient.invalidateQueries({ queryKey: CONTACTS_KEY });
      await queryClient.invalidateQueries({ queryKey: PROFILE_KEY });
      resetContactForm();
      setNotice(editingContactId ? "Emergency contact updated." : "Emergency contact added.");
    } catch (saveError) {
      setError(saveError instanceof Error ? saveError.message : "Could not save emergency contact.");
    } finally {
      setBusy(false);
    }
  }

  async function deleteContact(id: number) {
    setError(null);
    setBusy(true);
    try {
      await passengerApi.deletePassengerContact(id);
      await queryClient.invalidateQueries({ queryKey: CONTACTS_KEY });
      await queryClient.invalidateQueries({ queryKey: PROFILE_KEY });
      if (editingContactId === id) resetContactForm();
      setNotice("Emergency contact removed.");
    } catch (deleteError) {
      setError(deleteError instanceof Error ? deleteError.message : "Could not remove emergency contact.");
    } finally {
      setBusy(false);
    }
  }

  async function makePrimary(id: number) {
    setError(null);
    setBusy(true);
    try {
      await passengerApi.setPrimaryPassengerContact(id);
      await queryClient.invalidateQueries({ queryKey: CONTACTS_KEY });
      setNotice("Primary emergency contact updated.");
    } catch (primaryError) {
      setError(primaryError instanceof Error ? primaryError.message : "Could not set the primary contact.");
    } finally {
      setBusy(false);
    }
  }

  if (profile.isLoading) return <Text style={styles.muted}>Loading passenger profile...</Text>;

  const missingProfile = profile.error instanceof ApiError && profile.error.status === 404;
  if (profile.isError && !missingProfile) {
    return (
      <ErrorState
        title="Passenger profile unavailable"
        message={profile.error instanceof Error ? profile.error.message : "Try again."}
        onRetry={() => void profile.refetch()}
      />
    );
  }

  return (
    <View style={{ gap: spacing.md }}>
      {error ? <ErrorState title="Could not save changes" message={error} /> : null}
      {notice ? <Text style={styles.success}>{notice}</Text> : null}

      {profile.data ? (
        <>
          <AppCard>
            <View className="flex-row items-start justify-between">
              <View className="flex-1">
                <Text style={styles.heading}>Passenger details</Text>
                <Text style={styles.primaryValue}>{profile.data.full_name}</Text>
                <Text style={styles.muted}>ZUGU ID · {profile.data.passenger_id}</Text>
              </View>
              <StatusBadge
                label={profile.data.account_status.replace("_", " ")}
                tone={profile.data.account_status === "ACTIVE" ? "green" : "red"}
              />
            </View>
            <View style={{ gap: 7, marginTop: 16 }}>
              <Info label="Date of birth" value={profile.data.date_of_birth || "Not provided"} />
              <Info label="Gender" value={profile.data.gender.replaceAll("_", " ") || "Not provided"} />
              <Info label="Address" value={[profile.data.address, profile.data.sub_county, profile.data.district].filter(Boolean).join(", ") || "Not provided"} />
              <Info label="Bio" value={profile.data.bio || "Not provided"} />
              <Info label="Profile completion" value={profile.data.profile_completed ? "Complete" : "Incomplete"} />
            </View>
            <View className="mt-4">
              <PrimaryButton title="Edit passenger details" onPress={startProfileEdit} />
            </View>
          </AppCard>

          <AppCard>
            <Text style={styles.heading}>Verification and account</Text>
            {verification.isLoading || account.isLoading ? (
              <Text style={[styles.muted, { marginTop: 8 }]}>Loading status...</Text>
            ) : null}
            {verification.isError || account.isError ? (
              <ErrorState
                title="Could not load status"
                message="Refresh to check your verification and account status."
                onRetry={() => {
                  void verification.refetch();
                  void account.refetch();
                }}
              />
            ) : null}
            {verification.data ? <Info label="Verification" value={verification.data.status.replace("_", " ")} /> : null}
            {account.data ? <Info label="Account" value={account.data.account_status.replace("_", " ")} /> : null}
            {verification.data?.history[0]?.rejection_reason ? (
              <Text style={styles.warning}>Review note: {verification.data.history[0].rejection_reason}</Text>
            ) : null}
          </AppCard>

          <AppCard>
            <Text style={styles.heading}>Emergency contacts</Text>
            {contacts.isLoading ? <Text style={styles.muted}>Loading contacts...</Text> : null}
            {contacts.isError ? (
              <ErrorState
                title="Could not load contacts"
                message={contacts.error instanceof Error ? contacts.error.message : "Try again."}
                onRetry={() => void contacts.refetch()}
              />
            ) : null}
            {contacts.data?.length === 0 ? <Text style={styles.muted}>No emergency contacts added.</Text> : null}
            {contacts.data?.map((item) => (
              <View key={item.id} className="mt-3 rounded-xl bg-zugu-background p-3">
                <View className="flex-row items-start justify-between">
                  <View className="flex-1">
                    <Text style={styles.primaryValue}>{item.full_name}</Text>
                    <Text style={styles.muted}>{item.relationship} · {item.phone_number}</Text>
                    {item.email ? <Text style={styles.muted}>{item.email}</Text> : null}
                  </View>
                  {item.is_primary ? <StatusBadge label="Primary" tone="blue" /> : null}
                </View>
                <View className="mt-3 flex-row gap-2">
                  <SmallAction label="Edit" onPress={() => beginContactEdit(item)} />
                  {!item.is_primary ? <SmallAction label="Set primary" onPress={() => void makePrimary(item.id)} /> : null}
                  <SmallAction label="Delete" onPress={() => Alert.alert(
                    "Remove emergency contact?",
                    "This contact will be deleted from your profile.",
                    [
                      { text: "Keep", style: "cancel" },
                      { text: "Delete", style: "destructive", onPress: () => void deleteContact(item.id) },
                    ],
                  )} />
                </View>
              </View>
            ))}
            <View style={{ gap: 10, marginTop: 16 }}>
              <Text style={styles.subheading}>{editingContactId ? "Edit contact" : "Add a contact"}</Text>
              <TextInputField label="Full name" value={contact.full_name} onChangeText={(value) => setContact({ ...contact, full_name: value })} />
              <TextInputField label="Relationship" value={contact.relationship} onChangeText={(value) => setContact({ ...contact, relationship: value })} />
              <TextInputField label="Phone number" value={contact.phone_number} onChangeText={(value) => setContact({ ...contact, phone_number: value })} keyboardType="phone-pad" />
              <TextInputField label="Email (optional)" value={contact.email} onChangeText={(value) => setContact({ ...contact, email: value })} keyboardType="email-address" />
              <Pressable onPress={() => setContact({ ...contact, is_primary: !contact.is_primary })} accessibilityRole="checkbox" accessibilityState={{ checked: contact.is_primary }}>
                <Text style={styles.link}>{contact.is_primary ? "✓ Set as primary contact" : "Set as primary contact"}</Text>
              </Pressable>
              <PrimaryButton title={editingContactId ? "Save contact" : "Add emergency contact"} onPress={() => void saveContact()} loading={busy} />
              {editingContactId ? <SecondaryButton title="Cancel edit" onPress={resetContactForm} disabled={busy} /> : null}
            </View>
          </AppCard>
        </>
      ) : (
        <AppCard>
          <Text style={styles.heading}>Create passenger profile</Text>
          <Text style={styles.muted}>Your personal details stay private and are used to complete your passenger account.</Text>
          {profile.isError && !missingProfile ? <Text style={styles.warning}>{profile.error.message}</Text> : null}
          {profileForm(values, setValues)}
          <PrimaryButton title="Create passenger profile" onPress={() => void saveProfile()} loading={busy} />
        </AppCard>
      )}

      {editing && profile.data ? (
        <AppCard>
          <Text style={styles.heading}>Edit passenger details</Text>
          {profileForm(values, setValues)}
          <PrimaryButton title="Save profile" onPress={() => void saveProfile()} loading={busy} />
          <SecondaryButton title="Cancel" onPress={() => setEditing(false)} disabled={busy} />
        </AppCard>
      ) : null}
    </View>
  );
}

function profileForm(
  values: PassengerProfileFields,
  setValues: (values: PassengerProfileFields) => void,
) {
  return (
    <View style={{ gap: 10, marginVertical: 14 }}>
      <TextInputField label="Date of birth (YYYY-MM-DD)" value={values.date_of_birth ?? ""} onChangeText={(date_of_birth) => setValues({ ...values, date_of_birth })} placeholder="1990-01-31" />
      <Text style={styles.subheading}>Gender (optional)</Text>
      <View className="flex-row flex-wrap gap-2">
        {GENDERS.map((gender) => (
          <Pressable key={gender} onPress={() => setValues({ ...values, gender })} className="rounded-full px-3 py-2" style={{ backgroundColor: values.gender === gender ? colors.lightBlue : colors.background }}>
            <Text style={{ color: values.gender === gender ? colors.green : colors.text, fontSize: 11 }}>{gender.replaceAll("_", " ")}</Text>
          </Pressable>
        ))}
      </View>
      <TextInputField label="Address" value={values.address} onChangeText={(address) => setValues({ ...values, address })} />
      <TextInputField label="District *" value={values.district} onChangeText={(district) => setValues({ ...values, district })} />
      <TextInputField label="Sub-county" value={values.sub_county} onChangeText={(sub_county) => setValues({ ...values, sub_county })} />
      <TextInputField label="Bio" value={values.bio} onChangeText={(bio) => setValues({ ...values, bio })} />
    </View>
  );
}

function Info({ label, value }: { label: string; value: string }) {
  return <View className="flex-row justify-between gap-3"><Text style={styles.muted}>{label}</Text><Text style={styles.value}>{value}</Text></View>;
}

function SmallAction({ label, onPress }: { label: string; onPress: () => void }) {
  return (
    <Pressable
      accessibilityRole="button"
      onPress={onPress}
      style={{ backgroundColor: colors.green, borderRadius: 10, paddingHorizontal: 12, paddingVertical: 8 }}
    >
      <Text style={{ color: colors.white, fontFamily: typography.family.bold, fontSize: 11 }}>{label}</Text>
    </Pressable>
  );
}

const styles = {
  heading: { color: colors.text, fontFamily: typography.family.extraBold, fontSize: 16, marginBottom: 8 },
  subheading: { color: colors.text, fontFamily: typography.family.bold, fontSize: 13 },
  primaryValue: { color: colors.text, fontFamily: typography.family.bold, fontSize: 13 },
  value: { color: colors.text, fontFamily: typography.family.semiBold, fontSize: 12, flexShrink: 1, textAlign: "right" as const },
  muted: { color: colors.muted, fontFamily: typography.family.medium, fontSize: 12, lineHeight: 18 },
  success: { color: colors.green, fontFamily: typography.family.semiBold, fontSize: 12 },
  warning: { color: colors.orange, fontFamily: typography.family.semiBold, fontSize: 12, marginTop: 8 },
  link: { color: colors.blue, fontFamily: typography.family.bold, fontSize: 11 },
};
