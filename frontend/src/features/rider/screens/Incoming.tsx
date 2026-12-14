import { Icon } from "../../../components/common/Icon";
import { StatusBar, Avatar, Verified } from "../../../components/common/Brand";
import { Button } from "../../../components/buttons/Button";
import { Map } from "../../../components/maps/Map";

export function Incoming({ go }: { go: (s: string) => void }) {
  return (
    <div className="screen incoming-screen">
      <StatusBar light />
      <div className="incoming-map">
        <Map route rider={false} />
      </div>
      <div className="incoming-overlay">
        <div className="incoming-top">
          <span>NEW RIDE REQUEST</span>
          <div className="timer">
            <svg viewBox="0 0 40 40">
              <circle cx="20" cy="20" r="17" />
              <circle className="progress-ring" cx="20" cy="20" r="17" />
            </svg>
            <b>12</b>
          </div>
        </div>
        <h1>Pickup nearby</h1>
        <div className="passenger-mini">
          <Avatar size={46} />
          <div>
            <b>Amina Nansubuga</b>
            <span>
              <Icon name="star" size={14} /> 4.8 · 34 trips
            </span>
          </div>
          <Verified />
        </div>
        <div className="request-route">
          <div>
            <i />
            <span />
            <i />
          </div>
          <section>
            <small>PICKUP · 1.2 KM AWAY</small>
            <b>Kitara Road, Stanbic Bank</b>
            <small>DESTINATION · 4.2 KM</small>
            <b>Hoima Regional Referral Hospital</b>
          </section>
        </div>
        <div className="request-facts">
          <span>
            <Icon name="clock" />
            <b>14 min</b>
            <small>Estimated time</small>
          </span>
          <span>
            <Icon name="navigation" />
            <b>5.4 km</b>
            <small>Total distance</small>
          </span>
          <span>
            <Icon name="wallet" />
            <b>6,500</b>
            <small>Est. fare (UGX)</small>
          </span>
        </div>
        <div className="request-buttons">
          <Button kind="secondary" onClick={() => go("dashboard")}>
            Decline
          </Button>
          <Button onClick={() => go("accepted")}>Accept ride</Button>
        </div>
      </div>
    </div>
  );
}
