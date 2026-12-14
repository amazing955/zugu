import { Icon } from "../../../components/common/Icon";
import { StatusBar, Avatar, Verified } from "../../../components/common/Brand";
import { Button } from "../../../components/buttons/Button";
import { Map } from "../../../components/maps/Map";

export function Accepted({ go }: { go: (s: string) => void }) {
  return (
    <div className="screen map-screen">
      <StatusBar />
      <Map route rider={false}>
        <div className="map-top simple">
          <button className="icon-button white">
            <Icon name="back" />
          </button>
          <div className="eta-pill">
            <small>PICKUP IN</small>
            <b>4 min · 1.2 km</b>
          </div>
          <button className="icon-button white">
            <Icon name="shield" />
          </button>
        </div>
        <div className="you-marker route-you">
          <Icon name="navigation" size={16} />
        </div>
      </Map>
      <div className="accepted-sheet">
        <div className="handle" />
        <div className="passenger-card">
          <Avatar size={54} />
          <div>
            <span>YOUR PASSENGER</span>
            <b>Amina Nansubuga</b>
            <small>
              <Icon name="star" size={13} /> 4.8 · 34 trips
            </small>
          </div>
          <Verified />
        </div>
        <div className="contact-actions">
          <button>
            <Icon name="phone" />
            <span>Call</span>
          </button>
          <button>
            <Icon name="message" />
            <span>Message</span>
          </button>
        </div>
        <div className="pickup-detail">
          <span>
            <Icon name="pin" />
          </span>
          <div>
            <small>PICKUP LOCATION</small>
            <b>Kitara Road, opposite Stanbic Bank</b>
            <p>
              Passenger is wearing a <strong>green jacket</strong>
            </p>
          </div>
        </div>
        <div className="pin-verify">
          <Icon name="lock" />
          <div>
            <b>Verify trip PIN at pickup</b>
            <span>Ask the passenger for their 4-digit PIN</span>
          </div>
        </div>
        <Button onClick={() => go("navigation")}>
          <Icon name="navigation" /> Navigate to passenger
        </Button>
      </div>
    </div>
  );
}
