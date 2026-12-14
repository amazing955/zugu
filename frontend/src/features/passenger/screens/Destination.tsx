import { Icon } from "../../../components/common/Icon";
import { StatusBar } from "../../../components/common/Brand";
import { TopBar } from "../../../components/common/TopBar";
import { Button } from "../../../components/buttons/Button";
import { Field } from "../../../components/inputs/Field";
import { Map } from "../../../components/maps/Map";

export function Destination({ go }: { go: (s: string) => void }) {
  const places = [
    ["Hoima Regional Referral Hospital", "Kabalega Road · 1.8 km"],
    ["Hoima Central Market", "Main Street · 2.4 km"],
    ["Kijungu Hill Hotel", "Kijungu Road · 3.1 km"],
  ];
  return (
    <div className="screen scroll-screen">
      <StatusBar />
      <TopBar title="Choose destination" onBack={() => go("home")} />
      <main className="page destination-page">
        <div className="route-inputs">
          <span className="route-line" />
          <Field placeholder="" value="Your current location" />
          <Field placeholder="Where are you going?" />
        </div>
        <button className="use-location">
          <Icon name="target" />
          <span>
            <b>Choose on map</b>
            <small>Move the pin to your destination</small>
          </span>
          <Icon name="arrow" />
        </button>
        <div className="section-title">
          <h3>Suggested in Hoima</h3>
          <span>Recent</span>
        </div>
        <div className="place-list">
          {places.map((p, i) => (
            <button key={p[0]} onClick={() => go("fare")}>
              <span className="place-icon">
                <Icon name={i === 0 ? "shield" : "pin"} />
              </span>
              <span>
                <b>{p[0]}</b>
                <small>{p[1]}</small>
              </span>
              <Icon name="arrow" />
            </button>
          ))}
        </div>
        <div className="mini-map">
          <Map rider={false} />
        </div>
        <Button onClick={() => go("fare")}>Confirm destination</Button>
      </main>
    </div>
  );
}
