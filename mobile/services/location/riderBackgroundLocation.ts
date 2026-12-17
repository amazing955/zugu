import * as Location from "expo-location";
import * as TaskManager from "expo-task-manager";
import { API_BASE_URL } from "../api/client";
import { readAccessToken, readRefreshToken, saveAccessToken } from "../secureTokens";

export const RIDER_LOCATION_TASK = "ZUGU_RIDER_BACKGROUND_LOCATION";

interface LocationTaskPayload {
  locations?: Location.LocationObject[];
}

TaskManager.defineTask(RIDER_LOCATION_TASK, async ({ data, error }) => {
  if (error || !data) return;
  const locations = (data as LocationTaskPayload).locations;
  const latest = locations?.[locations.length - 1];
  if (!latest) return;

  try {
    let token = await readAccessToken();
    if (!token) return;
    const sendLocation = () => fetch(`${API_BASE_URL}/riders/location/`, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${token}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        latitude: latest.coords.latitude,
        longitude: latest.coords.longitude,
      }),
    });
    let response = await sendLocation();
    if (response.status === 401) {
      const refresh = await readRefreshToken();
      if (!refresh) return;
      const refreshResponse = await fetch(`${API_BASE_URL}/accounts/token/refresh/`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh }),
      });
      if (!refreshResponse.ok) return;
      const refreshed = await refreshResponse.json() as { access?: string };
      if (!refreshed.access) return;
      token = refreshed.access;
      await saveAccessToken(token);
      response = await sendLocation();
    }
    if (!response.ok) return;
  } catch {
    // The next location event retries; never crash the background task.
  }
});

export async function isRiderBackgroundLocationRunning() {
  return Location.hasStartedLocationUpdatesAsync(RIDER_LOCATION_TASK);
}

export async function startRiderBackgroundLocation() {
  const permission = await Location.requestBackgroundPermissionsAsync();
  if (permission.status !== "granted") return false;

  const alreadyStarted = await Location.hasStartedLocationUpdatesAsync(RIDER_LOCATION_TASK);
  if (!alreadyStarted) {
    await Location.startLocationUpdatesAsync(RIDER_LOCATION_TASK, {
      accuracy: Location.Accuracy.Balanced,
      timeInterval: 15000,
      // Send periodic updates even when the rider is stationary.
      distanceInterval: 0,
      pausesUpdatesAutomatically: false,
      showsBackgroundLocationIndicator: true,
      foregroundService: {
        notificationTitle: "ZUGU rider is online",
        notificationBody: "Sharing your location to receive nearby ride requests and support active trips.",
        notificationColor: "#087A43",
      },
    });
  }
  return true;
}

export async function stopRiderBackgroundLocation() {
  const started = await Location.hasStartedLocationUpdatesAsync(RIDER_LOCATION_TASK);
  if (started) await Location.stopLocationUpdatesAsync(RIDER_LOCATION_TASK);
}
