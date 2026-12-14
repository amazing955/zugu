import { Icon } from "../../../components/common/Icon";
import { StatusBar, Avatar } from "../../../components/common/Brand";
import { Map } from "../../../components/maps/Map";

export function Trip({ go }: { go: (s: string) => void }) {
  return (
    <div className="screen map-screen">
      <StatusBar />
      <Map route rider={false}>
        <div className="trip-top">
          <div>
            <small>TRIP IN PROGRESS</small>
            <b>8 min remaining</b>
          </div>
          <button>
            <Icon name="share" /> Share trip
          </button>
        </div>
        <div className="moving-rider trip-bike">
          <Icon name="bike" />
        </div>
        <button className="sos">
          <b>SOS</b>
          <span>Emergency</span>
        </button>
      </Map>
      <div className="trip-sheet">
        <div className="handle" />
        <div className="trip-progress">
          <i />
        </div>
        <div className="trip-head">
          <div>
            <span>Heading to</span>
            <b>Hoima Regional Referral Hospital</b>
            <small>2.7 km · Arrival 10:24 AM</small>
          </div>
          <Avatar size={46} rider />
        </div>
        <div className="safety-actions">
          <button>
            <Icon name="shield" />
            <span>
              <b>Safety centre</b>
              <small>Help & incident reporting</small>
            </span>
            <Icon name="arrow" />
          </button>
          <button>
            <Icon name="phone" />
            <span>
              <b>Call Samuel</b>
              <small>Your verified rider</small>
            </span>
            <Icon name="arrow" />
          </button>
        </div>
        <button className="demo-link" onClick={() => go("complete")}>
          Demo: complete trip →
        </button>
      </div>
    </div>
  );
}
