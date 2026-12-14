import { Icon } from "../../../components/common/Icon";
import { StatusBar } from "../../../components/common/Brand";
import { Button } from "../../../components/buttons/Button";
import { RiderCard } from "../../../components/cards/RiderCard";
import { Map } from "../../../components/maps/Map";

export function Found({
  go,
  approaching = false,
}: {
  go: (s: string) => void;
  approaching?: boolean;
}) {
  return (
    <div className="screen map-screen">
      <StatusBar />
      <Map route>
        <div className="map-top simple">
          <button className="icon-button white" onClick={() => go("home")}>
            <Icon name="back" />
          </button>
          <div className="eta-pill">
            <small>{approaching ? "ARRIVING IN" : "RIDER FOUND"}</small>
            <b>{approaching ? "3 min" : "2 min away"}</b>
          </div>
          <button className="icon-button white">
            <Icon name="shield" />
          </button>
        </div>
        <div className="moving-rider">
          <Icon name="bike" />
        </div>
      </Map>
      <div className="found-sheet">
        <div className="handle" />
        {!approaching && (
          <div className="found-success">
            <span>
              <Icon name="check" />
            </span>
            <div>
              <b>Your verified rider is on the way</b>
              <small>Confirm the bike and plate before boarding</small>
            </div>
          </div>
        )}
        <RiderCard approaching={approaching} />
        {approaching && (
          <div className="pin-card">
            <Icon name="lock" />
            <div>
              <small>YOUR TRIP PIN</small>
              <b>4 8 2 6</b>
              <span>Share only after confirming the rider</span>
            </div>
          </div>
        )}
        <div className="contact-actions">
          <button>
            <Icon name="phone" />
            <span>Call</span>
          </button>
          <button>
            <Icon name="message" />
            <span>Message</span>
          </button>
          {approaching && (
            <button>
              <Icon name="share" />
              <span>Share</span>
            </button>
          )}
        </div>
        <div className="pickup-line">
          <Icon name="pin" />
          <span>
            <small>PICKUP POINT</small>
            <b>Kitara Road, opposite Stanbic Bank</b>
          </span>
        </div>
        <Button onClick={() => go(approaching ? "trip" : "approaching")}>
          {approaching ? "I’m on the motorcycle" : "Track rider"}
        </Button>
        <button className="cancel-link">Cancel ride</button>
      </div>
    </div>
  );
}
