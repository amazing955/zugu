import { Icon } from "../../../components/common/Icon";
import { StatusBar, Avatar, Verified } from "../../../components/common/Brand";
import { Button } from "../../../components/buttons/Button";
import { Map } from "../../../components/maps/Map";
import { BottomNav } from "../../../components/navigation/BottomNav";

export function Home({ go, name }: { go: (s: string) => void; name?: string }) {
  return (
    <div className="screen map-screen">
      <StatusBar />
      <Map>
        <div className="map-top">
          <button className="avatar-button" onClick={() => go("profile")}>
            <Avatar size={42} />
          </button>
          <div className="city-pill">
            <span>Operating in</span>
            <b>Hoima City</b>
          </div>
          <button className="icon-button white">
            <Icon name="bell" />
            <i />
          </button>
        </div>
        <button className="locate">
          <Icon name="target" />
        </button>
      </Map>
      <div className="ride-sheet">
        <div className="handle" />
        <div className="sheet-heading">
          <div>
            <span className="hello">Good morning, {name || "Amina"}</span>
            <h1>Where to?</h1>
          </div>
          <Verified>Safety active</Verified>
        </div>
        <button className="location-field">
          <span className="location-bullet blue" />
          <div>
            <small>PICKUP</small>
            <b>Your current location</b>
          </div>
          <Icon name="target" size={18} />
        </button>
        <button className="location-field destination-field" onClick={() => go("destination")}>
          <span className="location-bullet orange" />
          <div>
            <small>DESTINATION</small>
            <b>Where are you going?</b>
          </div>
          <Icon name="arrow" size={18} />
        </button>
        <Button onClick={() => go("destination")}>Find a ride</Button>
      </div>
      <BottomNav active="home" go={go} />
    </div>
  );
}
