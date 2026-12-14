import { useState } from "react";
import { Pressable, Text, TextInput, View } from "react-native";
import { colors, inputStyles, radii, spacing, typography } from "../../theme/tokens";

interface TextInputFieldProps {
  label: string;
  value: string;
  onChangeText: (value: string) => void;
  placeholder?: string;
  keyboardType?: "default" | "email-address" | "phone-pad" | "number-pad";
  autoCapitalize?: "none" | "sentences" | "words" | "characters";
  autoComplete?: "email" | "name" | "off" | "password" | "tel" | "username" | "one-time-code";
  secureTextEntry?: boolean;
  error?: string;
  textContentType?: "emailAddress" | "newPassword" | "password" | "telephoneNumber" | "username" | "oneTimeCode";
  maxLength?: number;
}

export function TextInputField({
  label,
  value,
  onChangeText,
  placeholder,
  keyboardType = "default",
  autoCapitalize = "none",
  autoComplete = "off",
  secureTextEntry = false,
  error,
  textContentType,
  maxLength,
}: TextInputFieldProps) {
  const [passwordVisible, setPasswordVisible] = useState(false);
  const [focused, setFocused] = useState(false);
  const isSecret = secureTextEntry && !passwordVisible;

  return (
    <View style={{ gap: 8 }}>
      <Text style={{ color: colors.text, fontFamily: typography.family.bold, fontSize: 12 }}>
        {label}
      </Text>
      <View
        style={{
          minHeight: inputStyles.height,
          flexDirection: "row",
          alignItems: "center",
          borderWidth: focused || error ? 1.5 : 1,
          borderColor: error ? colors.red : focused ? colors.blue : "#E5EAF2",
          borderRadius: radii.md,
          backgroundColor: focused ? "#FCFDFF" : "#F9FAFC",
          paddingHorizontal: spacing.lg,
        }}
      >
        <TextInput
          className="flex-1 py-3"
          style={{
            color: colors.text,
            fontFamily: typography.family.semiBold,
            fontSize: 14,
          }}
          value={value}
          onChangeText={onChangeText}
          onFocus={() => setFocused(true)}
          onBlur={() => setFocused(false)}
          placeholder={placeholder}
          placeholderTextColor="#9AA6B7"
          keyboardType={keyboardType}
          autoCapitalize={autoCapitalize}
          autoComplete={autoComplete}
          textContentType={textContentType}
          secureTextEntry={isSecret}
          maxLength={maxLength}
          autoCorrect={false}
          accessibilityLabel={label}
          selectionColor={colors.blue}
        />
        {secureTextEntry ? (
          <Pressable
            accessibilityRole="button"
            accessibilityLabel={passwordVisible ? "Hide password" : "Show password"}
            onPress={() => setPasswordVisible((visible) => !visible)}
            hitSlop={10}
            className="pl-3 py-2"
          >
            <Text style={{ color: colors.blue, fontFamily: typography.family.extraBold, fontSize: 11 }}>
              {passwordVisible ? "HIDE" : "SHOW"}
            </Text>
          </Pressable>
        ) : null}
      </View>
      {error ? (
        <Text style={{ color: colors.red, fontFamily: typography.family.medium, fontSize: 11 }}>
          {error}
        </Text>
      ) : null}
    </View>
  );
}
