import { useState } from "react";
import { Alert, Pressable, Text, View } from "react-native";
import * as DocumentPicker from "expo-document-picker";
import * as ImagePicker from "expo-image-picker";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AppCard } from "../cards/AppCard";
import { ErrorState } from "../common/ErrorState";
import { PrimaryButton } from "../common/PrimaryButton";
import { SecondaryButton } from "../common/SecondaryButton";
import { StatusBadge } from "../common/StatusBadge";
import { TextInputField } from "../common/TextInputField";
import { ApiError } from "../../services/api/client";
import { updateCurrentUser } from "../../services/api/auth";
import * as riderApi from "../../services/api/riders";
import type {
  MotorcycleFields,
  OwnershipType,
  RiderDocumentType,
  RiderProfileFields,
} from "../../services/api/riders";
import type { UploadFile } from "../../services/api/uploads";
import { colors, spacing, typography } from "../../theme/tokens";

const PROFILE_KEY = ["rider", "profile"];
const MOTORCYCLE_KEY = ["rider", "motorcycles"];
const DOCUMENT_KEY = ["rider", "documents"];
const OWNERSHIP_TYPES: OwnershipType[] = ["OWNED", "LEASED", "BORROWED"];
const DOCUMENT_TYPES: RiderDocumentType[] = [
  "NATIONAL_ID",
  "DRIVING_PERMIT",
  "MOTORCYCLE_LOGBOOK",
  "INSURANCE",
  "OTHER",
];
const MAX_DOCUMENT_SIZE = 5 * 1024 * 1024;
const ALLOWED_DOCUMENT_EXTENSIONS = [".pdf", ".jpg", ".jpeg", ".png"];

const EMPTY_PROFILE: RiderProfileFields = {
  date_of_birth: "",
  address: "",
  district: "",
  emergency_contact_name: "",
  emergency_contact_phone: "",
};
const EMPTY_MOTORCYCLE: MotorcycleFields = {
  registration_number: "",
  make: "",
  model: "",
  color: "",
  ownership_type: "OWNED",
  is_primary: true,
};

export function RiderProfileSection() {
  const queryClient = useQueryClient();
  const [profileFields, setProfileFields] = useState<RiderProfileFields>(EMPTY_PROFILE);
  const [editingProfile, setEditingProfile] = useState(false);
  const [registration, setRegistration] = useState({
    national_id: "",
    ...EMPTY_PROFILE,
    motorcycle: { ...EMPTY_MOTORCYCLE },
  });
  const [motorcycleFields, setMotorcycleFields] = useState<MotorcycleFields>(EMPTY_MOTORCYCLE);
  const [motorcyclePhoto, setMotorcyclePhoto] = useState<UploadFile | undefined>();
  const [editingMotorcycleId, setEditingMotorcycleId] = useState<number | null>(null);
  const [documentType, setDocumentType] = useState<RiderDocumentType>("NATIONAL_ID");
  const [documentNumber, setDocumentNumber] = useState("");
  const [documentFile, setDocumentFile] = useState<UploadFile | undefined>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const profile = useQuery({ queryKey: PROFILE_KEY, queryFn: riderApi.getRiderProfile });
  const verification = useQuery({
    queryKey: ["rider", "verification"],
    queryFn: riderApi.getRiderVerification,
    enabled: Boolean(profile.data),
  });
  const motorcycles = useQuery({
    queryKey: MOTORCYCLE_KEY,
    queryFn: riderApi.getRiderMotorcycles,
    enabled: Boolean(profile.data),
  });
  const documents = useQuery({
    queryKey: DOCUMENT_KEY,
    queryFn: riderApi.getRiderDocuments,
    enabled: Boolean(profile.data),
  });

  async function refreshRiderData() {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: PROFILE_KEY }),
      queryClient.invalidateQueries({ queryKey: MOTORCYCLE_KEY }),
      queryClient.invalidateQueries({ queryKey: DOCUMENT_KEY }),
      queryClient.invalidateQueries({ queryKey: ["rider", "verification"] }),
    ]);
  }

  async function createProfile() {
    setError(null);
    setNotice(null);
    const form = registration;
    if (!form.national_id.trim()) return setError("National ID is required.");
    if (!isDate(form.date_of_birth)) return setError("Enter date of birth as YYYY-MM-DD.");
    if (!form.address.trim() || !form.district.trim()) return setError("Address and district are required for verification.");
    if (!form.motorcycle.registration_number.trim() || !form.motorcycle.make.trim()) {
      return setError("Motorcycle registration number and make are required.");
    }

    setBusy(true);
    try {
      await riderApi.registerRiderProfile({
        national_id: form.national_id.trim(),
        date_of_birth: form.date_of_birth,
        address: form.address.trim(),
        district: form.district.trim(),
        emergency_contact_name: form.emergency_contact_name.trim(),
        emergency_contact_phone: form.emergency_contact_phone.trim(),
        motorcycle: {
          ...form.motorcycle,
          registration_number: form.motorcycle.registration_number.trim(),
          make: form.motorcycle.make.trim(),
          model: form.motorcycle.model.trim(),
          color: form.motorcycle.color.trim(),
        },
      });
      await refreshRiderData();
      setNotice("Rider profile registered. Upload the required documents to submit for review.");
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Could not register your rider profile.");
    } finally {
      setBusy(false);
    }
  }

  function startProfileEdit() {
    if (!profile.data) return;
    setProfileFields({
      date_of_birth: profile.data.date_of_birth ?? "",
      address: profile.data.address,
      district: profile.data.district,
      emergency_contact_name: profile.data.emergency_contact_name,
      emergency_contact_phone: profile.data.emergency_contact_phone,
    });
    setEditingProfile(true);
  }

  async function saveProfile() {
    setError(null);
    setNotice(null);
    if (!isDate(profileFields.date_of_birth)) {
      setError("Enter date of birth as YYYY-MM-DD.");
      return;
    }
    if (!profileFields.address.trim() || !profileFields.district.trim()) {
      setError("Address and district are required for rider verification.");
      return;
    }
    setBusy(true);
    try {
      await riderApi.updateRiderProfile({
        ...profileFields,
        address: profileFields.address.trim(),
        district: profileFields.district.trim(),
      });
      await queryClient.invalidateQueries({ queryKey: PROFILE_KEY });
      setNotice("Rider profile updated.");
      setEditingProfile(false);
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Could not update your profile.");
    } finally {
      setBusy(false);
    }
  }

  async function chooseProfilePhoto() {
    try {
      const result = await ImagePicker.launchImageLibraryAsync({
        mediaTypes: ["images"],
        allowsEditing: true,
        quality: 0.85,
      });
      if (result.canceled) return;
      const asset = result.assets[0];
      if (!asset) return;
      const photo: UploadFile = {
        uri: asset.uri,
        name: asset.fileName || "rider-profile.jpg",
        type: asset.mimeType || "image/jpeg",
        webFile: asset.file,
      };
      setError(null);
      setBusy(true);
      await updateCurrentUser({ profile_photo: photo });
      await queryClient.invalidateQueries({ queryKey: ["account", "current-user"] });
      await queryClient.invalidateQueries({ queryKey: PROFILE_KEY });
      setNotice("Profile photo updated.");
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Could not upload the profile photo.");
    } finally {
      setBusy(false);
    }
  }

  function editMotorcycle(item: riderApi.Motorcycle) {
    setEditingMotorcycleId(item.id);
    setMotorcycleFields({
      registration_number: item.registration_number,
      make: item.make,
      model: item.model,
      color: item.color,
      year: item.year ?? undefined,
      ownership_type: item.ownership_type,
      is_primary: item.is_primary,
    });
    setMotorcyclePhoto(undefined);
  }

  function clearMotorcycleForm() {
    setEditingMotorcycleId(null);
    setMotorcycleFields({ ...EMPTY_MOTORCYCLE });
    setMotorcyclePhoto(undefined);
  }

  async function saveMotorcycle() {
    setError(null);
    setNotice(null);
    if (!motorcycleFields.registration_number.trim() || !motorcycleFields.make.trim()) {
      setError("Motorcycle registration number and make are required.");
      return;
    }
    if (
      motorcycleFields.year !== undefined &&
      (!Number.isInteger(motorcycleFields.year) ||
        motorcycleFields.year < 1900 ||
        motorcycleFields.year > new Date().getFullYear() + 1)
    ) {
      setError("Enter a valid motorcycle manufacturing year.");
      return;
    }
    const payload = {
      ...motorcycleFields,
      registration_number: motorcycleFields.registration_number.trim(),
      make: motorcycleFields.make.trim(),
    };
    setBusy(true);
    try {
      if (editingMotorcycleId) {
        await riderApi.updateRiderMotorcycle(editingMotorcycleId, payload);
        setNotice("Motorcycle details updated.");
      } else {
        await riderApi.createRiderMotorcycle(payload, motorcyclePhoto);
        setNotice("Motorcycle registered.");
      }
      await queryClient.invalidateQueries({ queryKey: MOTORCYCLE_KEY });
      await queryClient.invalidateQueries({ queryKey: PROFILE_KEY });
      clearMotorcycleForm();
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Could not save the motorcycle.");
    } finally {
      setBusy(false);
    }
  }

  async function deleteMotorcycle(id: number) {
    setError(null);
    setBusy(true);
    try {
      await riderApi.deleteRiderMotorcycle(id);
      await queryClient.invalidateQueries({ queryKey: MOTORCYCLE_KEY });
      await queryClient.invalidateQueries({ queryKey: PROFILE_KEY });
      setNotice("Motorcycle removed.");
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Could not remove the motorcycle.");
    } finally {
      setBusy(false);
    }
  }

  async function chooseDocument() {
    try {
      const result = await DocumentPicker.getDocumentAsync({
        type: ["application/pdf", "image/jpeg", "image/png"],
        copyToCacheDirectory: true,
        multiple: false,
      });
      if (result.canceled) return;
      const asset = result.assets[0];
      if (!asset) return;
      const extension = `.${asset.name.split(".").pop()?.toLowerCase() ?? ""}`;
      if (!ALLOWED_DOCUMENT_EXTENSIONS.includes(extension)) {
        setError("Only PDF, JPG, JPEG, and PNG documents are accepted.");
        return;
      }
      if (asset.size !== undefined && asset.size > MAX_DOCUMENT_SIZE) {
        setError("Document file cannot exceed 5 MB.");
        return;
      }
      setDocumentFile({
        uri: asset.uri,
        name: asset.name,
        type: asset.mimeType || (extension === ".pdf" ? "application/pdf" : `image/${extension.slice(1)}`),
        size: asset.size,
        webFile: asset.file,
      });
      setError(null);
    } catch (pickerError) {
      setError(errorMessage(pickerError));
    }
  }

  async function uploadDocument() {
    setError(null);
    setNotice(null);
    if (!documentFile) return setError("Choose a document to upload.");
    setBusy(true);
    try {
      await riderApi.uploadRiderDocument(documentType, documentNumber.trim(), documentFile);
      await queryClient.invalidateQueries({ queryKey: DOCUMENT_KEY });
      await queryClient.invalidateQueries({ queryKey: PROFILE_KEY });
      setDocumentFile(undefined);
      setDocumentNumber("");
      setNotice("Verification document submitted.");
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Could not upload the document.");
    } finally {
      setBusy(false);
    }
  }

  async function submitForReview() {
    setError(null);
    setNotice(null);
    setBusy(true);
    try {
      await riderApi.submitRiderVerification();
      await refreshRiderData();
      setNotice("Rider profile submitted for review.");
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Could not submit for review.");
    } finally {
      setBusy(false);
    }
  }

  if (profile.isLoading) return <Text style={styles.muted}>Loading rider profile...</Text>;
  const missingProfile = profile.error instanceof ApiError && profile.error.status === 404;
  if (profile.isError && !missingProfile) {
    return (
      <ErrorState
        title="Rider profile unavailable"
        message={profile.error instanceof Error ? profile.error.message : "Try again."}
        onRetry={() => void profile.refetch()}
      />
    );
  }

  return (
    <View style={{ gap: spacing.md }}>
      {error ? <ErrorState title="Could not save changes" message={error} /> : null}
      {notice ? <Text style={styles.success}>{notice}</Text> : null}

      {!profile.data ? (
        <AppCard>
          <Text style={styles.heading}>Register rider profile</Text>
          <Text style={styles.muted}>Enter your details and primary motorcycle. Your account will remain unverified until the submitted documents are reviewed.</Text>
          <View style={styles.form}>
            <TextInputField label="National ID *" value={registration.national_id} onChangeText={(national_id) => setRegistration({ ...registration, national_id })} />
            <TextInputField label="Date of birth (YYYY-MM-DD) *" value={registration.date_of_birth} onChangeText={(date_of_birth) => setRegistration({ ...registration, date_of_birth })} placeholder="1990-01-31" />
            <TextInputField label="Address *" value={registration.address} onChangeText={(address) => setRegistration({ ...registration, address })} />
            <TextInputField label="District *" value={registration.district} onChangeText={(district) => setRegistration({ ...registration, district })} />
            <TextInputField label="Emergency contact name" value={registration.emergency_contact_name} onChangeText={(emergency_contact_name) => setRegistration({ ...registration, emergency_contact_name })} />
            <TextInputField label="Emergency contact phone" value={registration.emergency_contact_phone} onChangeText={(emergency_contact_phone) => setRegistration({ ...registration, emergency_contact_phone })} keyboardType="phone-pad" />
            <Text style={styles.subheading}>Primary motorcycle</Text>
            <TextInputField label="Registration number *" value={registration.motorcycle.registration_number} onChangeText={(registration_number) => setRegistration({ ...registration, motorcycle: { ...registration.motorcycle, registration_number } })} autoCapitalize="characters" />
            <TextInputField label="Make *" value={registration.motorcycle.make} onChangeText={(make) => setRegistration({ ...registration, motorcycle: { ...registration.motorcycle, make } })} autoCapitalize="words" />
            <TextInputField label="Model" value={registration.motorcycle.model} onChangeText={(model) => setRegistration({ ...registration, motorcycle: { ...registration.motorcycle, model } })} autoCapitalize="words" />
            <TextInputField label="Colour" value={registration.motorcycle.color} onChangeText={(color) => setRegistration({ ...registration, motorcycle: { ...registration.motorcycle, color } })} autoCapitalize="words" />
            <ChoiceRow values={OWNERSHIP_TYPES} selected={registration.motorcycle.ownership_type} onSelect={(ownership_type) => setRegistration({ ...registration, motorcycle: { ...registration.motorcycle, ownership_type } })} />
            <PrimaryButton title="Register rider profile" onPress={() => void createProfile()} loading={busy} />
          </View>
        </AppCard>
      ) : (
        <>
          <AppCard>
            <View className="flex-row items-start justify-between">
              <View className="flex-1">
                <Text style={styles.heading}>Rider profile</Text>
                <Text style={styles.primaryValue}>{profile.data.username}</Text>
                <Text style={styles.muted}>{profile.data.zugu_id || "ZUGU ID pending"}</Text>
              </View>
              <StatusBadge label={profile.data.status.replace("_", " ")} tone={riderStatusTone(profile.data.status)} />
            </View>
            <View style={styles.rows}>
              <Info label="National ID" value={profile.data.national_id} />
              <Info label="Date of birth" value={profile.data.date_of_birth || "Not provided"} />
              <Info label="Address" value={[profile.data.address, profile.data.district].filter(Boolean).join(", ") || "Not provided"} />
              <Info label="Account status" value={profile.data.account_status.replace("_", " ")} />
              <Info label="Phone" value={profile.data.phone_number || "Not provided"} />
            </View>
            <View style={{ gap: 10, marginTop: 16 }}>
              <Pressable
                accessibilityRole="button"
                accessibilityLabel="Edit rider details"
                onPress={startProfileEdit}
                disabled={busy}
                style={{ minHeight: 50, width: "100%", alignItems: "center", justifyContent: "center", borderRadius: 999, backgroundColor: "#078447", borderWidth: 1, borderColor: "#078447", elevation: 3, opacity: busy ? 0.7 : 1 }}
              >
                <Text style={{ color: colors.white, fontFamily: typography.family.extraBold, fontSize: 13 }}>Edit rider details</Text>
              </Pressable>
              <Pressable
                accessibilityRole="button"
                accessibilityLabel="Update rider photo"
                accessibilityState={{ disabled: busy, busy }}
                onPress={() => void chooseProfilePhoto()}
                disabled={busy}
                style={{ minHeight: 50, width: "100%", alignItems: "center", justifyContent: "center", borderRadius: 999, backgroundColor: "#078447", borderWidth: 1, borderColor: "#078447", elevation: 3, opacity: busy ? 0.7 : 1 }}
              >
                <Text style={{ color: colors.white, fontFamily: typography.family.extraBold, fontSize: 13 }}>{busy ? "Please wait..." : "Update rider photo"}</Text>
              </Pressable>
            </View>
            {editingProfile ? (
              <View style={styles.form}>
                <TextInputField label="Date of birth (YYYY-MM-DD)" value={profileFields.date_of_birth} onChangeText={(date_of_birth) => setProfileFields({ ...profileFields, date_of_birth })} />
                <TextInputField label="Address" value={profileFields.address} onChangeText={(address) => setProfileFields({ ...profileFields, address })} />
                <TextInputField label="District" value={profileFields.district} onChangeText={(district) => setProfileFields({ ...profileFields, district })} />
                <TextInputField label="Emergency contact name" value={profileFields.emergency_contact_name} onChangeText={(emergency_contact_name) => setProfileFields({ ...profileFields, emergency_contact_name })} />
                <TextInputField label="Emergency contact phone" value={profileFields.emergency_contact_phone} onChangeText={(emergency_contact_phone) => setProfileFields({ ...profileFields, emergency_contact_phone })} keyboardType="phone-pad" />
                <PrimaryButton title="Save rider details" onPress={() => void saveProfile()} loading={busy} />
                <SecondaryButton title="Cancel" onPress={() => setEditingProfile(false)} disabled={busy} />
              </View>
            ) : null}
          </AppCard>

          <AppCard>
            <Text style={styles.heading}>Verification and account status</Text>
            {verification.isLoading ? <Text style={styles.muted}>Loading verification status...</Text> : null}
            {verification.isError ? <ErrorState title="Could not load verification" message={verification.error.message} onRetry={() => void verification.refetch()} /> : null}
            {verification.data ? (
              <View style={styles.rows}>
                <Info label="Verification" value={verification.data.status.replace("_", " ")} />
                <Info label="Account" value={verification.data.account_status.replace("_", " ")} />
                {verification.data.history[0] ? <Info label="Latest review" value={verification.data.history[0].comments || verification.data.history[0].decision} /> : null}
              </View>
            ) : null}
            {profile.data.status === "VERIFIED" && profile.data.account_status === "ACTIVE" ? (
              <Text style={styles.success}>Verified rider features are available to this active account.</Text>
            ) : (
              <Text style={styles.warning}>Trip-acceptance and other verified-rider actions remain unavailable until the backend marks this rider VERIFIED and ACTIVE.</Text>
            )}
          </AppCard>

          <AppCard>
            <Text style={styles.heading}>Motorcycles</Text>
            {motorcycles.isLoading ? <Text style={styles.muted}>Loading motorcycles...</Text> : null}
            {motorcycles.isError ? <ErrorState title="Could not load motorcycles" message={motorcycles.error.message} onRetry={() => void motorcycles.refetch()} /> : null}
            {motorcycles.data?.map((item) => (
              <View key={item.id} className="mt-3 rounded-xl bg-zugu-background p-3">
                <View className="flex-row items-start justify-between">
                  <View className="flex-1">
                    <Text style={styles.primaryValue}>{item.registration_number}</Text>
                    <Text style={styles.muted}>{[item.make, item.model, item.color, item.year].filter(Boolean).join(" · ")}</Text>
                  </View>
                  <StatusBadge label={item.is_verified ? "Verified" : "Unverified"} tone={item.is_verified ? "green" : "orange"} />
                </View>
                <Text style={styles.muted}>Ownership: {item.ownership_type.toLowerCase()}</Text>
                {item.is_primary ? <Text style={styles.link}>Primary motorcycle</Text> : null}
                <View className="mt-2 flex-row flex-wrap gap-2">
                  <SmallAction label="Edit" onPress={() => editMotorcycle(item)} />
                  {!item.is_primary ? <SmallAction label="Make primary" onPress={() => void riderApi.setPrimaryRiderMotorcycle(item.id).then(refreshRiderData).catch((e: unknown) => setError(errorMessage(e)))} /> : null}
                  {!item.is_primary && !item.is_verified ? (
                    <SmallAction label="Delete" onPress={() => Alert.alert("Delete motorcycle?", "This motorcycle will be removed.", [
                      { text: "Cancel", style: "cancel" },
                      { text: "Delete", style: "destructive", onPress: () => void deleteMotorcycle(item.id) },
                    ])} />
                  ) : null}
                </View>
              </View>
            ))}
            <View style={styles.form}>
              <Text style={styles.subheading}>{editingMotorcycleId ? "Edit motorcycle" : "Register another motorcycle"}</Text>
              <TextInputField label="Registration number *" value={motorcycleFields.registration_number} onChangeText={(registration_number) => setMotorcycleFields({ ...motorcycleFields, registration_number })} autoCapitalize="characters" />
              <TextInputField label="Make *" value={motorcycleFields.make} onChangeText={(make) => setMotorcycleFields({ ...motorcycleFields, make })} autoCapitalize="words" />
              <TextInputField label="Model" value={motorcycleFields.model} onChangeText={(model) => setMotorcycleFields({ ...motorcycleFields, model })} autoCapitalize="words" />
              <TextInputField label="Colour" value={motorcycleFields.color} onChangeText={(color) => setMotorcycleFields({ ...motorcycleFields, color })} autoCapitalize="words" />
              <TextInputField label="Year" value={motorcycleFields.year?.toString() ?? ""} onChangeText={(year) => setMotorcycleFields({ ...motorcycleFields, year: year ? Number(year) : undefined })} keyboardType="number-pad" />
              <ChoiceRow values={OWNERSHIP_TYPES} selected={motorcycleFields.ownership_type} onSelect={(ownership_type) => setMotorcycleFields({ ...motorcycleFields, ownership_type })} />
              {!editingMotorcycleId ? (
                <Pressable
                  accessibilityRole="button"
                  accessibilityLabel="Choose motorcycle photo"
                  onPress={() => void chooseMotorcyclePhoto(setMotorcyclePhoto, setError)}
                  disabled={busy}
                  style={{ minHeight: 50, width: "100%", alignItems: "center", justifyContent: "center", borderRadius: 999, backgroundColor: "#078447", borderWidth: 1, borderColor: "#078447", elevation: 3, opacity: busy ? 0.7 : 1 }}
                >
                  <Text style={{ color: colors.white, fontFamily: typography.family.extraBold, fontSize: 13 }}>
                    {motorcyclePhoto ? `Photo selected: ${motorcyclePhoto.name}` : "Choose motorcycle photo (optional)"}
                  </Text>
                </Pressable>
              ) : null}
              <Pressable
                accessibilityRole="button"
                accessibilityLabel={editingMotorcycleId ? "Save motorcycle" : "Add motorcycle"}
                accessibilityState={{ disabled: busy, busy }}
                onPress={() => void saveMotorcycle()}
                disabled={busy}
                style={{ minHeight: 50, width: "100%", alignItems: "center", justifyContent: "center", borderRadius: 999, backgroundColor: "#078447", borderWidth: 1, borderColor: "#078447", elevation: 3, opacity: busy ? 0.7 : 1 }}
              >
                <Text style={{ color: colors.white, fontFamily: typography.family.extraBold, fontSize: 13 }}>
                  {busy ? "Please wait..." : editingMotorcycleId ? "Save motorcycle" : "Add motorcycle"}
                </Text>
              </Pressable>
              {editingMotorcycleId ? <SecondaryButton title="Cancel edit" onPress={clearMotorcycleForm} disabled={busy} /> : null}
            </View>
          </AppCard>

          <AppCard>
            <Text style={styles.heading}>Verification documents</Text>
            <Text style={styles.muted}>PDF, JPG, JPEG, or PNG · maximum 5 MB per file.</Text>
            {documents.isLoading ? <Text style={styles.muted}>Loading documents...</Text> : null}
            {documents.isError ? <ErrorState title="Could not load documents" message={documents.error.message} onRetry={() => void documents.refetch()} /> : null}
            {documents.data?.length === 0 ? <Text style={styles.muted}>No documents submitted.</Text> : null}
            {documents.data?.map((doc) => (
              <View key={doc.id} className="mt-3 rounded-xl bg-zugu-background p-3">
                <View className="flex-row items-center justify-between gap-2">
                  <View className="flex-1">
                    <Text style={styles.primaryValue}>{doc.document_type.replaceAll("_", " ")}</Text>
                    <Text style={styles.muted}>Submitted {new Date(doc.uploaded_at).toLocaleDateString()}</Text>
                  </View>
                  <StatusBadge label={doc.status} tone={doc.status === "APPROVED" ? "green" : doc.status === "REJECTED" ? "red" : "orange"} />
                </View>
                {doc.rejection_reason ? <Text style={styles.warning}>{doc.rejection_reason}</Text> : null}
              </View>
            ))}
            <View style={styles.form}>
              <Text style={styles.subheading}>Upload a verification document</Text>
              <ChoiceRow values={DOCUMENT_TYPES} selected={documentType} onSelect={setDocumentType} />
              <TextInputField label="Document number (optional)" value={documentNumber} onChangeText={setDocumentNumber} autoCapitalize="characters" />
              <Pressable
                accessibilityRole="button"
                accessibilityLabel="Choose document"
                onPress={() => void chooseDocument()}
                disabled={busy}
                style={{
                  minHeight: 50,
                  width: "100%",
                  alignItems: "center",
                  justifyContent: "center",
                  borderRadius: 999,
                  backgroundColor: "#078447",
                  borderWidth: 1,
                  borderColor: "#078447",
                  elevation: 3,
                  opacity: busy ? 0.7 : 1,
                }}
              >
                <Text style={{ color: colors.white, fontFamily: typography.family.extraBold, fontSize: 13 }}>
                  {documentFile ? `Selected: ${documentFile.name}` : "Choose document"}
                </Text>
              </Pressable>
              <Pressable
                accessibilityRole="button"
                accessibilityLabel="Upload document"
                accessibilityState={{ disabled: busy || !documentFile, busy }}
                onPress={() => void uploadDocument()}
                disabled={busy || !documentFile}
                style={{
                  minHeight: 50,
                  width: "100%",
                  alignItems: "center",
                  justifyContent: "center",
                  borderRadius: 999,
                  backgroundColor: "#078447",
                  borderWidth: 1,
                  borderColor: "#078447",
                  elevation: 3,
                  opacity: busy || !documentFile ? 0.7 : 1,
                }}
              >
                <Text style={{ color: colors.white, fontFamily: typography.family.extraBold, fontSize: 13 }}>
                  {busy ? "Uploading..." : "Upload document"}
                </Text>
              </Pressable>
            </View>
            <Text style={styles.muted}>National ID, driving permit, and motorcycle logbook are required before the backend accepts a review submission.</Text>
            {profile.data.status !== "VERIFIED" && profile.data.account_status === "ACTIVE" ? (
              <View className="mt-4">
                <PrimaryButton title="Submit profile for verification" onPress={() => void submitForReview()} loading={busy} />
              </View>
            ) : null}
          </AppCard>
        </>
      )}
    </View>
  );
}

async function chooseMotorcyclePhoto(
  setPhoto: (photo: UploadFile | undefined) => void,
  setError: (message: string | null) => void,
) {
  try {
    const result = await ImagePicker.launchImageLibraryAsync({
      mediaTypes: ["images"],
      allowsEditing: true,
      quality: 0.85,
    });
    if (result.canceled) return;
    const asset = result.assets[0];
    if (!asset) return;
    setPhoto({
      uri: asset.uri,
      name: asset.fileName || "motorcycle.jpg",
      type: asset.mimeType || "image/jpeg",
      webFile: asset.file,
    });
    setError(null);
  } catch (pickerError) {
    setError(errorMessage(pickerError));
  }
}

function ChoiceRow<T extends string>({
  values,
  selected,
  onSelect,
}: {
  values: T[];
  selected: T;
  onSelect: (value: T) => void;
}) {
  return (
    <View className="flex-row flex-wrap gap-2">
      {values.map((value) => (
        <Pressable key={value} onPress={() => onSelect(value)} className="rounded-full px-3 py-2" style={{ backgroundColor: selected === value ? colors.lightBlue : colors.background }}>
          <Text style={{ color: selected === value ? colors.blue : colors.text, fontSize: 10 }}>{value.replaceAll("_", " ")}</Text>
        </Pressable>
      ))}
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

function isDate(value: string) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
  const date = new Date(`${value}T00:00:00Z`);
  return !Number.isNaN(date.valueOf()) && date.toISOString().slice(0, 10) === value;
}

function riderStatusTone(status: riderApi.RiderStatus): "green" | "orange" | "red" {
  if (status === "VERIFIED") return "green";
  if (status === "REJECTED" || status === "SUSPENDED") return "red";
  return "orange";
}

function errorMessage(error: unknown) {
  return error instanceof Error ? error.message : "The request failed.";
}

const styles = {
  heading: { color: colors.text, fontFamily: typography.family.extraBold, fontSize: 16, marginBottom: 8 },
  subheading: { color: colors.text, fontFamily: typography.family.bold, fontSize: 13 },
  primaryValue: { color: colors.text, fontFamily: typography.family.bold, fontSize: 13 },
  value: { color: colors.text, fontFamily: typography.family.semiBold, fontSize: 12, flexShrink: 1, textAlign: "right" as const },
  muted: { color: colors.muted, fontFamily: typography.family.medium, fontSize: 12, lineHeight: 18 },
  success: { color: colors.green, fontFamily: typography.family.semiBold, fontSize: 12 },
  warning: { color: colors.orange, fontFamily: typography.family.semiBold, fontSize: 12, lineHeight: 18 },
  link: { color: colors.blue, fontFamily: typography.family.bold, fontSize: 11 },
  form: { gap: 10, marginTop: 16 },
  rows: { gap: 8, marginTop: 12 },
};
