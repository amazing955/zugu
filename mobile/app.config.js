module.exports = ({ config }) => {
  const mapsApiKey = process.env.EXPO_PUBLIC_GOOGLE_MAPS_API_KEY;
  const googleWebClientId = process.env.EXPO_PUBLIC_GOOGLE_WEB_CLIENT_ID;
  const existingPlugins = config.plugins || [];
  const existingLocationPlugin = existingPlugins.find(
    (plugin) => Array.isArray(plugin) && plugin[0] === "expo-location",
  );
  const existingLocationOptions = Array.isArray(existingLocationPlugin)
    ? existingLocationPlugin[1] || {}
    : {};
  const plugins = existingPlugins.filter((plugin) => {
    const name = Array.isArray(plugin) ? plugin[0] : plugin;
    return name !== "expo-location" && name !== "expo-web-browser";
  });

  return {
    ...config,
    plugins: [
      ...plugins,
      "expo-web-browser",
      ["expo-location", {
        ...existingLocationOptions,
        locationWhenInUsePermission: "Allow ZUGU to use your location for pickup selection, rider matching and live trip safety.",
        locationAlwaysAndWhenInUsePermission: "Allow ZUGU to share your location while you are online or completing an active ride.",
        isAndroidBackgroundLocationEnabled: true,
        isAndroidForegroundServiceEnabled: true,
        isIosBackgroundLocationEnabled: true,
      }],
    ],
    extra: {
      ...config.extra,
      googleWebClientId,
    },
    ios: {
      ...config.ios,
      config: mapsApiKey ? { googleMapsApiKey: mapsApiKey } : config.ios?.config,
    },
    android: {
      ...config.android,
      config: mapsApiKey
        ? { ...config.android?.config, googleMaps: { apiKey: mapsApiKey } }
        : config.android?.config,
    },
  };
};
