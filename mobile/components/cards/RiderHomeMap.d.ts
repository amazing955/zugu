type RiderHomeMapCoordinates = { latitude: number; longitude: number };

export function RiderHomeMap(props: {
  target?: RiderHomeMapCoordinates | null;
  targetLabel?: string;
}): JSX.Element;
