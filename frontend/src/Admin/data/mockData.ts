export const platformActivity = [
  { date: "Nov 18", trips: 42, registrations: 18, emergencies: 2, incidents: 4 },
  { date: "Nov 19", trips: 55, registrations: 22, emergencies: 3, incidents: 5 },
  { date: "Nov 20", trips: 48, registrations: 19, emergencies: 1, incidents: 3 },
  { date: "Nov 21", trips: 68, registrations: 31, emergencies: 4, incidents: 6 },
  { date: "Nov 22", trips: 61, registrations: 27, emergencies: 2, incidents: 4 },
  { date: "Nov 23", trips: 74, registrations: 35, emergencies: 5, incidents: 7 },
  { date: "Nov 24", trips: 82, registrations: 29, emergencies: 3, incidents: 5 },
];

export const sampleMapMarkers = [
  { id: "trip-1", type: "trip", name: "Active trip ZUGU-TRIP-0048", lat: 0.3476, lng: 32.5825 },
  { id: "trip-2", type: "rider", name: "Available rider RD-018", lat: 0.3136, lng: 32.5811 },
  { id: "emergency-1", type: "emergency", name: "Critical emergency ZUG-SOS-0007", lat: 0.3354, lng: 32.5695 },
];

export const recentActivity = [
  { id: 1, icon: "verified", title: "Rider verification approved", reference: "ZUGU-RD-00241", time: "4 min ago", tone: "success" },
  { id: 2, icon: "alert", title: "New emergency reported", reference: "ZUG-SOS-0007", time: "11 min ago", tone: "danger" },
  { id: 3, icon: "trip", title: "Trip completed", reference: "ZUGU-TRIP-0048", time: "18 min ago", tone: "info" },
  { id: 4, icon: "incident", title: "New incident reported", reference: "ZUG-INC-2026-0041", time: "32 min ago", tone: "warning" },
  { id: 5, icon: "user", title: "New passenger registration", reference: "ZUGU-P-00891", time: "47 min ago", tone: "success" },
];

export const emergencyAlerts = [
  { id: 1, reference: "ZUG-SOS-0007", priority: "CRITICAL", location: "Kampala Road", time: "11 min ago", status: "ACTIVE" },
  { id: 2, reference: "ZUG-SOS-0006", priority: "HIGH", location: "Ntinda", time: "26 min ago", status: "RESPONDING" },
];
