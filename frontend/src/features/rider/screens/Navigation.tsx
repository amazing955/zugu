import { Icon } from "../../../components/common/Icon";
import { StatusBar, Avatar } from "../../../components/common/Brand";
import { Button } from "../../../components/buttons/Button";
import { Map } from "../../../components/maps/Map";

export function Navigation({ go }: { go: (s: string) => void }) {
  return (
    <div className="screen map-screen">
      <StatusBar />
      <Map route rider={false}>
        <div className="navigation-banner">
          <div>
            <Icon name="arrow" size={30} />
          </div>
          <span>
            <small>IN 200 METRES</small>
            <b>Turn right onto Main Street</b>
          </span>
        </div>
        <div className="you-marker nav-you">
          <Icon name="navigation" />
        </div>
        <button className="sos rider-sos">
          <b>SOS</b>
        </button>
      </Map>
      <div className="navigation-sheet">
        <div className="handle" />
        <div className="nav-progress">
          <span>Trip in progress</span>
          <b>8 min · 2.7 km</b>
          <i>
            <em />
          </i>
        </div>
        <div className="nav-passenger">
          <Avatar size={42} />
          <div>
            <b>Amina Nansubuga</b>
            <small>Destination: Hoima Regional Hospital</small>
          </div>
          <button>
            <Icon name="phone" />
          </button>
        </div>
        <div className="nav-actions">
          <button>
            <Icon name="shield" /> Safety centre
          </button>
          <button>
            <Icon name="message" /> Message
          </button>
        </div>
        <Button onClick={() => go("earnings")}>Complete trip</Button>
      </div>
    </div>
  );
}
