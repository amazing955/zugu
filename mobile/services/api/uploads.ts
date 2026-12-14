import { Platform } from "react-native";

export interface UploadFile {
  uri: string;
  name: string;
  type: string;
  size?: number;
  webFile?: Blob;
}

export async function createUploadForm(
  fields: Record<string, string>,
  fileField: string,
  file: UploadFile,
) {
  const form = new FormData();
  for (const [key, value] of Object.entries(fields)) form.append(key, value);

  if (Platform.OS === "web") {
    const blob = file.webFile ?? await (await fetch(file.uri)).blob();
    form.append(fileField, blob, file.name);
  } else {
    form.append(fileField, {
      uri: file.uri,
      name: file.name,
      type: file.type,
    } as unknown as Blob);
  }
  return form;
}
