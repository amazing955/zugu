import { useEffect, useState } from "react";
import { KeyboardAvoidingView, Platform, Pressable, ScrollView, Text, View } from "react-native";
import { StatusBar } from "expo-status-bar";
import * as WebBrowser from "expo-web-browser";
import * as ImagePicker from "expo-image-picker";
import * as DocumentPicker from "expo-document-picker";
import { useIdTokenAuthRequest } from "expo-auth-session/providers/google";
import { router } from "expo-router";
import { SafeAreaView } from "react-native-safe-area-context";
import Constants from "expo-constants";
import { AppHeader } from "../../components/common/AppHeader";
import { BrandLogo } from "../../components/common/BrandLogo";
import { ErrorState } from "../../components/common/ErrorState";
import { PrimaryButton } from "../../components/common/PrimaryButton";
import { SecondaryButton } from "../../components/common/SecondaryButton";
import { TextInputField } from "../../components/common/TextInputField";
import { RoleToggle } from "../../components/forms/RoleToggle";
import { requestPhoneVerification, registerRiderApplication } from "../../services/api/auth";
import type { UploadFile } from "../../services/api/uploads";
import { ApiError } from "../../services/api/client";
import { useAuthStore } from "../../store/authStore";
import type { MobileUserRole } from "../../types/auth";
import { colors, radii, spacing, typography } from "../../theme/tokens";

WebBrowser.maybeCompleteAuthSession();
const googleClientId = Constants.expoConfig?.extra?.googleWebClientId || process.env.EXPO_PUBLIC_GOOGLE_WEB_CLIENT_ID || "";

function normalizeUgandanPhone(value: string) {
  const compact = value.replace(/[\s().-]/g, "");
  if (compact.startsWith("0")) return `+256${compact.slice(1)}`;
  if (compact.startsWith("256")) return `+${compact}`;
  return compact;
}

function uploadFromPicker(asset: { uri: string; name?: string; fileName?: string | null; mimeType?: string | null; type?: string | null; file?: Blob }): UploadFile {
  return {
    uri: asset.uri,
    name: asset.name || asset.fileName || `upload-${Date.now()}`,
    type: asset.mimeType || asset.type || "application/octet-stream",
    ...(asset.file ? { webFile: asset.file } : {}),
  };
}

export default function RegisterScreen() {
  const register = useAuthStore((state) => state.register);
  const login = useAuthStore((state) => state.login);
  const setSelectedRole = useAuthStore((state) => state.setSelectedRole);
  const isLoading = useAuthStore((state) => state.isLoading);
  const [role, setRole] = useState<MobileUserRole>("PASSENGER");
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [password, setPassword] = useState("");
  const [password2, setPassword2] = useState("");
  const [code, setCode] = useState("");
  const [codeRequested, setCodeRequested] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [nationalId, setNationalId] = useState("");
  const [dateOfBirth, setDateOfBirth] = useState("");
  const [address, setAddress] = useState("");
  const [district, setDistrict] = useState("");
  const [emergencyName, setEmergencyName] = useState("");
  const [emergencyPhone, setEmergencyPhone] = useState("");
  const [plate, setPlate] = useState("");
  const [make, setMake] = useState("");
  const [model, setModel] = useState("");
  const [color, setColor] = useState("");
  const [ownership, setOwnership] = useState<"OWNED" | "LEASED" | "BORROWED">("OWNED");
  const [bikePhoto, setBikePhoto] = useState<UploadFile | null>(null);
  const [nationalIdFile, setNationalIdFile] = useState<UploadFile | null>(null);
  const [permitFile, setPermitFile] = useState<UploadFile | null>(null);
  const [logbookFile, setLogbookFile] = useState<UploadFile | null>(null);
  const [permitNumber, setPermitNumber] = useState("");
  const [logbookNumber, setLogbookNumber] = useState("");

  const [googleToken, setGoogleToken] = useState<string | null>(null);
  const [googleEmail, setGoogleEmail] = useState<string | null>(null);
  const [googleMode, setGoogleMode] = useState(false);
  const [googleSubmitting, setGoogleSubmitting] = useState(false);
  const [request, response, promptAsync] = useIdTokenAuthRequest(googleClientId ? { webClientId: googleClientId } : {});

  useEffect(() => {
    if (response?.type !== "success") return;
    const idToken = response.params.id_token;
    if (!idToken) {
      // The provider completed without the identity token required by the API.
      // eslint-disable-next-line react-hooks/set-state-in-effect
      setError("Google did not return an identity token. Please try again.");
      return;
    }
    setGoogleSubmitting(true);
    setError(null);
    // New Google accounts are passenger-only and must still verify a phone number.
    void (async () => {
      const { authenticateWithGoogle } = await import("../../services/api/auth");
      return authenticateWithGoogle(idToken);
    })()
      .then((result) => {
        if (result.access) {
          setError("This Google account is already registered. Please log in instead.");
          return;
        }
        setGoogleToken(idToken);
        setGoogleEmail(result.email || null);
        setGoogleMode(true);
      })
      .catch((requestError) => setError(requestError instanceof ApiError ? requestError.message : "Google registration could not be started."))
      .finally(() => setGoogleSubmitting(false));
  }, [response]);

  async function pickMotorcyclePhoto() {
    const permission = await ImagePicker.requestMediaLibraryPermissionsAsync();
    if (!permission.granted) {
      setError("Allow photo library access to upload your motorcycle picture.");
      return;
    }
    const result = await ImagePicker.launchImageLibraryAsync({ mediaTypes: ["images"], quality: 0.8 });
    if (!result.canceled && result.assets[0]) setBikePhoto(uploadFromPicker(result.assets[0]));
  }

  async function pickDocument(setFile: (file: UploadFile) => void) {
    const result = await DocumentPicker.getDocumentAsync({
      type: ["application/pdf", "image/jpeg", "image/png"],
      copyToCacheDirectory: true,
      multiple: false,
    });
    if (!result.canceled && result.assets[0]) setFile(uploadFromPicker(result.assets[0]));
  }

  function validateDetails() {
    if (username.trim().length < 3) return "Username must be at least 3 characters.";
    if (!/^\+256[0-9]{9}$/.test(normalizeUgandanPhone(phone))) return "Enter a valid Uganda phone number, for example +2567XXXXXXXX.";
    if (email && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) return "Enter a valid email address.";
    if (password.length < 8) return "Password must be at least 8 characters.";
    if (password !== password2) return "Passwords do not match.";
    if (role === "RIDER") {
      if (!nationalId.trim() || !dateOfBirth.trim() || !address.trim() || !district.trim()) return "Complete your National ID, date of birth, address and district.";
      if (!/^\d{4}-\d{2}-\d{2}$/.test(dateOfBirth)) return "Enter date of birth in YYYY-MM-DD format.";
      if (!plate.trim() || !make.trim() || !ownership) return "Enter your motorcycle number plate, make and ownership type.";
      if (!bikePhoto || !nationalIdFile || !permitFile || !logbookFile) return "Upload the motorcycle picture, National ID, driving permit and motorcycle logbook.";
    }
    return null;
  }

  async function sendCode() {
    const validationError = validateDetails();
    if (validationError) { setError(validationError); return; }
    setSubmitting(true);
    setError(null);
    try {
      await requestPhoneVerification(normalizeUgandanPhone(phone));
      setCodeRequested(true);
    } catch (requestError) {
      setError(requestError instanceof ApiError ? requestError.message : "Could not send the verification code. Try again.");
    } finally {
      setSubmitting(false);
    }
  }

  async function finishRegistration() {
    const validationError = validateDetails();
    if (validationError) { setError(validationError); return; }
    if (!/^[0-9]{6}$/.test(code)) { setError("Enter the six-digit code sent to your phone."); return; }
    setSubmitting(true);
    setError(null);
    try {
      if (role === "PASSENGER") {
        await register({
          username: username.trim(), email: email.trim(), phone_number: normalizeUgandanPhone(phone),
          password, password2, verification_code: code, role,
        });
      } else {
        await registerRiderApplication({
          username: username.trim(), email: email.trim(), phone_number: normalizeUgandanPhone(phone),
          password, password2, verification_code: code, role,
          national_id: nationalId.trim(), date_of_birth: dateOfBirth.trim(), address: address.trim(), district: district.trim(),
          emergency_contact_name: emergencyName.trim(), emergency_contact_phone: normalizeUgandanPhone(emergencyPhone),
          registration_number: plate.trim().toUpperCase(), make: make.trim(), model: model.trim(), color: color.trim(),
          ownership_type: ownership, motorcycle_photo: bikePhoto!, national_id_document: nationalIdFile!,
          driving_permit_document: permitFile!, motorcycle_logbook_document: logbookFile!,
          driving_permit_number: permitNumber.trim(), logbook_number: logbookNumber.trim(),
        });
        await login(username.trim(), password);
      }
      router.replace("/");
    } catch (requestError) {
      setError(requestError instanceof ApiError ? requestError.message : "Registration could not be completed. Check your details and try again.");
    } finally {
      setSubmitting(false);
    }
  }

  async function sendGooglePhoneCode() {
    if (!/^\+256[0-9]{9}$/.test(normalizeUgandanPhone(phone))) { setError("Enter a valid Uganda phone number."); return; }
    setSubmitting(true);
    setError(null);
    try {
      await requestPhoneVerification(normalizeUgandanPhone(phone));
      setCodeRequested(true);
    } catch (requestError) {
      setError(requestError instanceof ApiError ? requestError.message : "Could not send the verification code.");
    } finally {
      setSubmitting(false);
    }
  }

  async function finishGoogleRegistration() {
    if (!googleToken || !/^[0-9]{6}$/.test(code)) { setError("Enter the six-digit phone verification code."); return; }
    setSubmitting(true);
    try {
      const { googleAuth } = useAuthStore.getState();
      const result = await googleAuth(googleToken, normalizeUgandanPhone(phone), code);
      if (result.access) router.replace("/");
    } catch (requestError) {
      setError(requestError instanceof ApiError ? requestError.message : "Google registration could not be completed.");
    } finally {
      setSubmitting(false);
    }
  }

  const fileButton = (label: string, file: UploadFile | null, action: () => void) => (
    <Pressable onPress={action} style={{ borderWidth: 1, borderColor: file ? colors.green : colors.border, borderStyle: "dashed", borderRadius: radii.md, padding: 13, backgroundColor: file ? "#F0F8F2" : "#FAFBFC" }}>
      <Text style={{ color: colors.ink, fontFamily: typography.family.bold, fontSize: 11 }}>{file ? "✓ " + label + " selected" : "＋ Upload " + label}</Text>
      <Text numberOfLines={1} style={{ color: colors.muted, fontFamily: typography.family.medium, fontSize: 10, marginTop: 4 }}>{file?.name || "PDF, JPG or PNG"}</Text>
    </Pressable>
  );

  return (
    <SafeAreaView className="flex-1 bg-white" edges={["top", "bottom"]}>
      <StatusBar style="dark" />
      <AppHeader title="Create your ZUGU account" onBack={() => router.back()} />
      <KeyboardAvoidingView className="flex-1" behavior={Platform.OS === "ios" ? "padding" : undefined}>
        <ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={{ flexGrow: 1, padding: spacing.xl, paddingBottom: 40, gap: spacing.md }}>
          <View className="mt-2 mb-2">
            <BrandLogo />
            <Text style={{ color: colors.text, fontFamily: typography.family.extraBold, fontSize: 25, marginTop: 18 }}>Let’s get you started.</Text>
            <Text style={{ color: colors.muted, fontFamily: typography.family.medium, fontSize: 12, marginTop: 5 }}>First, tell us how you want to use ZUGU.</Text>
          </View>

          {!googleMode ? (
            <>
              <RoleToggle role={role} onChange={(nextRole) => { setRole(nextRole); setSelectedRole(nextRole); setError(null); }} />
              {role === "PASSENGER" ? (
                <SecondaryButton title="Continue with Google" onPress={() => { if (!googleClientId) { setError("Google sign-in is not configured."); return; } void promptAsync(); }} disabled={!request || googleSubmitting} />
              ) : null}
              <Text style={{ color: colors.blue, fontFamily: typography.family.extraBold, fontSize: 11, letterSpacing: 1.1, marginTop: 4 }}>ACCOUNT DETAILS</Text>
              <TextInputField label="Username" placeholder="Choose a username" value={username} onChangeText={setUsername} autoComplete="username" textContentType="username" />
              <TextInputField label="Phone number" placeholder="+256 7XX XXX XXX" value={phone} onChangeText={setPhone} keyboardType="phone-pad" autoComplete="tel" textContentType="telephoneNumber" />
              <TextInputField label="Email (optional)" placeholder="name@example.com" value={email} onChangeText={setEmail} keyboardType="email-address" autoComplete="email" />
              <TextInputField label="Password" placeholder="At least 8 characters" value={password} onChangeText={setPassword} secureTextEntry autoComplete="password" textContentType="newPassword" />
              <TextInputField label="Confirm password" placeholder="Repeat your password" value={password2} onChangeText={setPassword2} secureTextEntry autoComplete="password" textContentType="newPassword" />

              {role === "RIDER" ? (
                <>
                  <View style={{ height: 1, backgroundColor: colors.border, marginVertical: 8 }} />
                  <Text style={{ color: colors.blue, fontFamily: typography.family.extraBold, fontSize: 11, letterSpacing: 1.1 }}>RIDER DETAILS</Text>
                  <TextInputField label="National ID number" placeholder="Enter your NIN" value={nationalId} onChangeText={setNationalId} autoCapitalize="characters" />
                  <TextInputField label="Date of birth" placeholder="YYYY-MM-DD" value={dateOfBirth} onChangeText={setDateOfBirth} />
                  <TextInputField label="Residential address" placeholder="Village, street or area" value={address} onChangeText={setAddress} />
                  <TextInputField label="District" placeholder="e.g. Hoima" value={district} onChangeText={setDistrict} />
                  <TextInputField label="Emergency contact name" placeholder="Contact person's full name" value={emergencyName} onChangeText={setEmergencyName} />
                  <TextInputField label="Emergency contact phone" placeholder="+256 7XX XXX XXX" value={emergencyPhone} onChangeText={setEmergencyPhone} keyboardType="phone-pad" />
                  <View style={{ height: 1, backgroundColor: colors.border, marginVertical: 8 }} />
                  <Text style={{ color: colors.blue, fontFamily: typography.family.extraBold, fontSize: 11, letterSpacing: 1.1 }}>MOTORCYCLE DETAILS</Text>
                  <TextInputField label="Number plate" placeholder="e.g. UFX 123A" value={plate} onChangeText={setPlate} autoCapitalize="characters" />
                  <TextInputField label="Motorcycle make" placeholder="e.g. Bajaj" value={make} onChangeText={setMake} autoCapitalize="words" />
                  <TextInputField label="Model (optional)" placeholder="e.g. Boxer" value={model} onChangeText={setModel} autoCapitalize="words" />
                  <TextInputField label="Colour (optional)" placeholder="Motorcycle colour" value={color} onChangeText={setColor} autoCapitalize="words" />
                  <Text style={{ color: colors.text, fontFamily: typography.family.bold, fontSize: 12 }}>Motorcycle ownership</Text>
                  <View className="flex-row gap-2">
                    {(["OWNED", "LEASED", "BORROWED"] as const).map((option) => (
                      <Pressable key={option} onPress={() => setOwnership(option)} style={{ flex: 1, paddingVertical: 12, borderRadius: radii.md, borderWidth: ownership === option ? 2 : 1, borderColor: ownership === option ? colors.green : colors.border, backgroundColor: ownership === option ? "#F0F8F2" : colors.white, alignItems: "center" }}>
                        <Text style={{ color: ownership === option ? colors.green : colors.muted, fontFamily: typography.family.bold, fontSize: 9 }}>{option}</Text>
                      </Pressable>
                    ))}
                  </View>
                  {fileButton("motorcycle picture", bikePhoto, () => void pickMotorcyclePhoto())}
                  <View style={{ height: 1, backgroundColor: colors.border, marginVertical: 8 }} />
                  <Text style={{ color: colors.blue, fontFamily: typography.family.extraBold, fontSize: 11, letterSpacing: 1.1 }}>VERIFICATION DOCUMENTS</Text>
                  <Text style={{ color: colors.muted, fontFamily: typography.family.medium, fontSize: 10, lineHeight: 16 }}>Upload clear photos or PDF copies. Your application is sent to the admin team as soon as you finish registration.</Text>
                  {fileButton("National ID", nationalIdFile, () => void pickDocument(setNationalIdFile))}
                  {fileButton("Driving permit", permitFile, () => void pickDocument(setPermitFile))}
                  <TextInputField label="Driving permit number (optional)" placeholder="Permit number" value={permitNumber} onChangeText={setPermitNumber} />
                  {fileButton("Motorcycle logbook", logbookFile, () => void pickDocument(setLogbookFile))}
                  <TextInputField label="Logbook number (optional)" placeholder="Logbook number" value={logbookNumber} onChangeText={setLogbookNumber} />
                </>
              ) : null}
              {codeRequested ? <TextInputField label="SMS verification code" placeholder="6-digit code" value={code} onChangeText={setCode} keyboardType="number-pad" autoComplete="one-time-code" textContentType="oneTimeCode" maxLength={6} /> : null}
              {error ? <ErrorState title="Check your details" message={error} /> : null}
              <Pressable
                accessibilityRole="button"
                accessibilityState={{ disabled: submitting || isLoading, busy: submitting || isLoading }}
                disabled={submitting || isLoading}
                onPress={() => void (codeRequested ? finishRegistration() : sendCode())}
                style={{
                  minHeight: 54,
                  width: "100%",
                  alignItems: "center",
                  justifyContent: "center",
                  borderRadius: radii.pill,
                  backgroundColor: "#078447",
                  borderWidth: 1,
                  borderColor: "#078447",
                  elevation: 4,
                  opacity: submitting || isLoading ? 0.75 : 1,
                }}
              >
                <Text style={{ color: colors.white, fontFamily: typography.family.extraBold, fontSize: 14 }}>
                  {submitting || isLoading ? "Please wait..." : codeRequested ? (role === "RIDER" ? "Submit rider application" : "Verify and create account") : "Send verification code"}
                </Text>
              </Pressable>
              {codeRequested ? <SecondaryButton title="Resend verification code" onPress={() => void sendCode()} disabled={submitting || isLoading} /> : null}
            </>
          ) : (
            <>
              <Text style={{ color: colors.text, fontFamily: typography.family.extraBold, fontSize: 18 }}>Verify your phone</Text>
              <Text style={{ color: colors.muted, fontFamily: typography.family.medium, fontSize: 11 }}>Google account: {googleEmail || "verified"}</Text>
              <TextInputField label="Phone number" placeholder="+256 7XX XXX XXX" value={phone} onChangeText={setPhone} keyboardType="phone-pad" autoComplete="tel" />
              {codeRequested ? <TextInputField label="SMS verification code" placeholder="6-digit code" value={code} onChangeText={setCode} keyboardType="number-pad" maxLength={6} /> : null}
              {error ? <ErrorState title="Google registration" message={error} /> : null}
              <PrimaryButton title={codeRequested ? "Verify phone and create account" : "Send phone verification code"} onPress={() => void (codeRequested ? finishGoogleRegistration() : sendGooglePhoneCode())} loading={submitting || googleSubmitting || isLoading} keepGreenWhenDisabled />
            </>
          )}
          <Text className="text-center" style={{ color: colors.muted, fontSize: 12, marginTop: 8 }}>
            Already have an account? <Text accessibilityRole="button" onPress={() => router.push("/(auth)/login")} style={{ color: colors.blue, fontFamily: typography.family.bold }}>Log in</Text>
          </Text>
        </ScrollView>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}
